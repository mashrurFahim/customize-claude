"""Sessions: terminal openers, opening, retiring and reaping chats, and the step offers."""

# ---------- openers: terminal tabs ----------
#
# From a terminal chat, new sessions open in iTerm2 tabs; anywhere else (the desktop app, a
# desktop-only folder, the print opener) flow.py prints a manual step and the band offers it.
# A tab is stored in a note's `iterm` field as its iTerm2 session id. Older notes may hold a
# "terminal:<tty>" or "tmux:<pane>" ref: those tabs are no longer driven.

def run(argv, input=None, label=None, env=None):
    """Run a command (or, under FLOW_DRY, print it). Returns (exit code, stdout)."""
    if DRY:
        print("DRY run: " + (label or shlex.join(argv)))
        return 0, "dry"
    try:
        r = subprocess.run(argv, input=input, capture_output=True, text=True, timeout=30, env=env)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def clean_env():
    """This environment minus the calling chat's own markers. osascript can launch iTerm2, and
    an app it launches inherits this environment: a new chat there would see
    CLAUDE_CODE_CHILD_SESSION and CLAUDE_PID and act as a child (no transcript saved)."""
    return {k: v for k, v in os.environ.items()
            if not (k.startswith("CLAUDE_CODE_") or k in ("CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT"))}


def osa(name, *args):
    code, out = run(["osascript", "-", *args], input=OSA[name],
                    label=f"osascript {name} {shlex.join(args)}", env=clean_env())
    return out if code == 0 else ""


OSA = {
    "iterm-new": '''on run argv
  set cmd to item 1 of argv
  set prof to item 2 of argv
  set tabTitle to item 3 of argv
  tell application "iTerm2"
    activate
    if (count of windows) is 0 then
      try
        set w to (create window with profile prof)
      on error
        set w to (create window with default profile)
      end try
    else
      set w to current window
      try
        tell w to create tab with profile prof
      on error
        tell w to create tab with default profile
      end try
    end if
    set s to current session of w
    tell s
      if tabTitle is not "" then set name to tabTitle
      write text cmd
    end tell
    return id of s
  end tell
end run''',
    "iterm-write": '''on run argv
  set target to item 1 of argv
  set msg to item 2 of argv
  tell application "iTerm2"
    repeat with w in windows
      repeat with t in tabs of w
        repeat with s in sessions of t
          if (id of s as text) is target then
            tell s to write text msg
            return "ok"
          end if
        end repeat
      end repeat
    end repeat
  end tell
  return "missing"
end run''',
    "iterm-close": '''on run argv
  set target to item 1 of argv
  tell application "iTerm2"
    repeat with w in windows
      repeat with t in tabs of w
        repeat with s in sessions of t
          if (id of s as text) is target then
            tell s to close
            return "ok"
          end if
        end repeat
      end repeat
    end repeat
  end tell
  return "missing"
end run''',
    "iterm-focus": '''on run argv
  set target to item 1 of argv
  tell application "iTerm2"
    repeat with w in windows
      repeat with t in tabs of w
        repeat with s in sessions of t
          if (id of s as text) is target then
            select w
            tell t to select
            tell s to select
            activate
            return "ok"
          end if
        end repeat
      end repeat
    end repeat
  end tell
  return "missing"
end run''',
}


def iterm_installed():
    return any(os.path.isdir(p) for p in ("/Applications/iTerm.app",
                                         os.path.join(HOME, "Applications", "iTerm.app")))


def opener():
    """The opener new sessions use: config "opener", or auto: iTerm2 on a Mac that has it,
    else print (a manual step)."""
    o = cfg()["opener"]
    if o == "iterm" and not IS_MAC:
        return "print"
    if o != "auto":
        return o
    return "iterm" if IS_MAC and iterm_installed() else "print"


def current_tab():
    """The iTerm2 session id of the tab this chat runs in, or '' when unknown."""
    it = os.environ.get("ITERM_SESSION_ID", "")
    return it.split(":", 1)[1] if ":" in it else it


def iterm_ref(ref):
    """The iTerm2 session id in a tab ref, or '' (none, or an old Terminal.app/tmux ref)."""
    if not ref or ref.startswith(("terminal:", "tmux:")):
        return ""
    return ref


def open_tab(folder, cmd, title=""):
    """Open a new iTerm2 tab in <folder> running <cmd>. Returns its ref, or ''."""
    if opener() != "iterm":
        return ""
    return osa("iterm-new", f"cd {sq(folder)} && {cmd}", cfg()["iterm_profile"], title)


def write_tab(ref, text):
    tid = iterm_ref(ref)
    return bool(tid) and IS_MAC and osa("iterm-write", tid, text.replace("\n", " ")) in ("ok", "dry")


def close_tab(ref):
    tid = iterm_ref(ref)
    if tid and IS_MAC:
        osa("iterm-close", tid)


def focus_tab(ref):
    tid = iterm_ref(ref)
    return bool(tid) and IS_MAC and osa("iterm-focus", tid) in ("ok", "dry")


def claude_cmd(prompt_file, session_id="", resume="", name="", model="", effort="", advisor=""):
    flag = f"--resume {resume}" if resume else f"--session-id {session_id}"
    if name:
        flag += f" --name {sq(name)}"
    if model:
        flag += f" --model {sq(model)}"
    if effort:
        flag += f" --effort {sq(effort)}"
    if advisor:
        flag += f" --advisor {sq(advisor)}"
    env = f"CLAUDE_CODE_SUBAGENT_MODEL={SUBAGENT_MODEL} " if cfg()["router"] else ""
    return f"{env}claude {flag} \"$(cat {sq(prompt_file)})\""


# ---------- sessions: open, retire ----------

def mode(folder=""):
    """terminal: flow.py opens tabs itself. manual: it prints a step for the user."""
    if os.environ.get("FLOW_MANUAL") == "1":
        return "manual"
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT") != "cli" and not FORCE_TERMINAL:
        return "manual"
    if protected(folder):
        return "manual"
    if opener() == "print" or IS_WIN:
        return "manual"
    return "terminal"


def model_id(model):
    """'sonnet' -> 'claude-sonnet-5-6' (the desktop app's model ids); a full id stays."""
    return "claude-" + re.sub(r"[ .]+", "-", MODELS[model].lower()) if model in MODELS else model


def model_line(model, effort):
    """The first message's model line for a desktop chat, which can't be started on a model:
    the chat switches itself (SKILL.md step 1). '' with no model."""
    if not model:
        return ""
    return f"\nModel: switch this chat to {pick_text(model, effort)} first (model {model_id(model)}" \
           + (f", effort {effort}" if effort else "") + ")."


def start_prompt(note, why, model="", effort=""):
    lines = {
        "start": "Start this subtask.",
        "relay": "The previous session hit the token limit. Continue from the Handoff section.",
    }
    return f"Run the session-flow skill. Your note: {note.path}\n{lines[why]}" + model_line(model, effort)


def save_prompt(name, prompt):
    os.makedirs(PROMPTS, exist_ok=True)
    pf = os.path.join(PROMPTS, f"{name}.md")
    with open(pf, "w") as f:
        f.write(prompt + "\n")
    return pf


def open_session(note, why, model="", effort=""):
    """Start a new session on <note>. Returns True when it was opened automatically.
    With no model given, the note's pick (else its suggestion) is used: start and relay."""
    how = ""
    if not model and not effort:
        model, effort, how = note_pick(note.meta)
        if model:
            print(f"MODEL {note.title()}: {pick_text(model, effort)} ({how})")
    folder = note.where()
    adv = advisor_for(model, note.meta.get("type", "")) if cfg()["router"] else ""
    # A terminal chat starts with --model/--effort; a desktop chat is told in its first message.
    desk_model = mode(folder) != "terminal"
    prompt = start_prompt(note, why, *((model, effort) if desk_model else ("", "")))
    name = note.session_name()
    title = name[:40]
    if DRY:
        print(f"DRY open ({why}): {note.path}")
    if mode(folder) == "terminal":
        sid = str(uuid.uuid4())
        pf = save_prompt(sid, prompt) if not DRY else os.path.join(PROMPTS, f"{sid}.md")
        how = opener()
        ref = open_tab(folder, claude_cmd(pf, session_id=sid, name=name, model=model, effort=effort, advisor=adv), title)
        if ref:
            if not DRY:
                note.set(session=sid, iterm=ref)
                note.save()
                print(f"OPENED {note.title()} in a new {how} tab ({sid})")
            return True
        if how:
            print(f"flow: the {how} opener could not open a tab; falling back to a manual step",
                  file=sys.stderr)
    step = {"kind": "start", "title": note.title(), "name": name, "folder": folder,
            "prompt": prompt, "note": note.path}
    if model:
        step.update(model=model, effort=effort, how=how, advisor=adv)
    offer(step)
    one = prompt.replace("\n", " ")
    pick = (f" --model {sq(model)}" if model else "") + (f" --effort {sq(effort)}" if effort else "") \
        + (f" --advisor {sq(adv)}" if adv else "")
    print("MANUAL STEP for the user: start a new Claude chat in\n"
          f"  {folder}\nand send this as the first message:\n  {one}\n"
          + (f"(The chat switches itself to {pick_text(model, effort)} first, only if it isn't already on it; approve if the app asks.)\n" if model else "")
          + (f"MANUAL: then type /advisor {adv} in that chat (the app cannot turn the advisor on by itself).\n" if adv else "")
          + f"(In a terminal: cd {sq(folder)} && claude --name {sq(name)}{pick} {sq(one)}\n"
          " In the desktop app, the session-flow band above the prompt has a button for this.)")
    return False


def offer(step):
    """Leave a step for the session-flow band: a button for it above this chat's prompt."""
    me = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if DRY or not me or NO_OFFER:
        return
    os.makedirs(PENDING, exist_ok=True)
    p = os.path.join(PENDING, f"{me}.json")
    with file_lock(p + ".lock"):
        try:
            with open(p) as f:
                data = json.load(f)
            if not isinstance(data.get("steps"), list):
                raise ValueError
        except Exception:
            data = {"steps": []}
        step = dict(step, id=f"{step['kind']}-{len(data['steps']) + 1}", at=now())
        data["steps"].append(step)
        write_atomic(p, json.dumps(data, indent=1))


def pid_alive(pid):
    if IS_WIN:
        try:
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
                return True
            return False
        except Exception:
            return True
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False


def pid_of(sid):
    d = os.path.join(CONFIG, "sessions")
    if not sid or not os.path.isdir(d):
        return None
    for f in os.listdir(d):
        if not f.endswith(".json"):
            continue
        try:
            with open(os.path.join(d, f)) as fh:
                data = json.load(fh)
        except Exception:
            continue
        if data.get("sessionId") == sid:
            try:
                pid = int(data.get("pid") or f[:-5])
            except ValueError:
                return None
            return pid if pid_alive(pid) else None
    return None


def find_chat(sid):
    base = os.path.join(CONFIG, "projects")
    if not os.path.isdir(base):
        return None
    for d in os.listdir(base):
        p = os.path.join(base, d, f"{sid}.jsonl")
        if os.path.isfile(p):
            return p
    return None


def detach(*args):
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if IS_WIN:
        kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, SELF, *args], **kw)


def retire(sid, tab="", auto_exit=False):
    """Retire a session: its history goes to the trash once its process ends. Only for a relayed
    chat or one the user asked to delete; a finished chat is never retired (see keep_step).
    With auto_exit, the terminal tab gets /exit typed into it and is closed."""
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", sid or ""):
        die(f"bad session id: {sid!r}", 2)
    term = mode() == "terminal"
    # A CLI chat is told to /exit even when no tab can be automated (print opener, not a Mac).
    cli = term or os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "cli"
    if DRY:
        print(f"DRY retire: {sid}")
        if not (term and tab and auto_exit):
            print(retire_step(cli))
        return
    os.makedirs(STATE, exist_ok=True)
    with file_lock(REAP_QUEUE + ".lock"):
        with open(REAP_QUEUE, "a") as f:
            f.write(f"{sid}\t{tab}\t{now()}\n")
    if term and tab and auto_exit:
        # Detached: let this turn end, type /exit into the tab, wait for the process, close the tab.
        detach("_exit-tab", sid, tab)
        print("RETIRING: this chat exits in a few seconds; its history goes to the trash (kept "
              f"{trash_days()} days).")
    else:
        # Detached: wait until the user ends this chat, then move it to the trash.
        detach("_reap-wait", sid)
        if not cli:
            offer({"kind": "delete", "title": "this chat"})
        print(retire_step(cli))


def keep_step():
    """A finished chat is kept, so it can be resumed later; only the user removes it."""
    cli = mode() == "terminal" or os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "cli"
    how = "Type /exit to close it when you like" if cli else "You can close it when you like"
    return ("KEPT: this chat's work is saved in its note, and the chat is kept so you can resume "
            f"it later. {how}; it is never moved to the trash.")


def retire_step(term):
    if term:
        return ("MANUAL STEP for the user: this chat's work is saved in its note. Type /exit to "
                f"close this chat; its history then goes to the trash (kept {trash_days()} days).")
    return ("MANUAL STEP for the user: this chat's work is saved in its note. "
            "You can delete this chat now.")


def exit_tab(sid, tab):
    time.sleep(6)
    if pid_of(sid):
        write_tab(tab, "/exit")
        for _ in range(60):
            if not pid_of(sid):
                break
            time.sleep(1)
    if not pid_of(sid):
        time.sleep(1)
        close_tab(tab)
    reap()


def reap_wait(sid):
    for _ in range(3600):
        if not pid_of(sid):
            break
        time.sleep(2)
    reap()


def reap():
    if os.path.isfile(REAP_QUEUE):
        with file_lock(REAP_QUEUE + ".lock"):
            keep = []
            with open(REAP_QUEUE) as fh:
                lines = fh.readlines()
            for line in lines:
                parts = line.rstrip("\n").split("\t")
                if not parts or not parts[0]:
                    continue
                sid = parts[0]
                if pid_of(sid):
                    keep.append(line)
                    continue
                src = find_chat(sid)
                if src:
                    dest = os.path.join(TRASH, dt.date.today().isoformat(),
                                        os.path.basename(os.path.dirname(src)))
                    os.makedirs(dest, exist_ok=True)
                    shutil.move(src, os.path.join(dest, os.path.basename(src)))
                    side = src[:-6]  # the chat's own folder, if any
                    if os.path.isdir(side):
                        shutil.move(side, os.path.join(dest, os.path.basename(side)))
                    log(f"trashed {sid} from {os.path.basename(os.path.dirname(src))}")
            write_atomic(REAP_QUEUE, "".join(keep))
    # Empty trash older than trash_days.
    if os.path.isdir(TRASH):
        cutoff = dt.date.today() - dt.timedelta(days=trash_days())
        for d in os.listdir(TRASH):
            try:
                if dt.date.fromisoformat(d) < cutoff:
                    shutil.rmtree(os.path.join(TRASH, d))
                    log(f"emptied trash {d}")
            except ValueError:
                pass


def log(msg):
    try:
        os.makedirs(STATE, exist_ok=True)
        with open(os.path.join(STATE, "flow.log"), "a") as f:
            f.write(f"{now()} {msg}\n")
    except OSError:
        pass
