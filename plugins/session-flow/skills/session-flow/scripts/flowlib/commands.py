"""The note commands: new, claim, add, split, finish, write, relay, start, goto, open-step."""

# ---------- commands ----------

def opt(args, name):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            die(f"{name} needs a value", 2)
        return args[i + 1]
    return ""


def model_opts(args, ttype, task):
    """--size, --model and --effort of new/add -> header fields {model, effort, suggested}."""
    size, model, effort = opt(args, "--size").upper(), opt(args, "--model").lower(), opt(args, "--effort").lower()
    if size and size not in SIZES:
        die("--size must be S, M or L", 2)
    if model and not valid_model(model):
        die("--model must be opus, sonnet, haiku or a full model id (claude-...)", 2)
    if effort and effort not in EFFORTS:
        die(f"--effort must be one of {', '.join(EFFORTS)}", 2)
    sug = ""
    if cfg()["router"]:
        m, e, _, why = suggest(ttype, task, size)
        sug = suggested_header(m, e, why)
    return {"model": model, "effort": effort, "suggested": sug}


def cmd_new(args):
    if len(args) < 2:
        die(f"usage: new <project-root> <job name> --type {TYPE_LIST} [--task TEXT] "
            "[--size S|M|L] [--model M] [--effort E] [--section ID]", 2)
    folder, job = os.path.abspath(args[0]), args[1]
    task = opt(args, "--task")
    ttype = task_type(opt(args, "--type"))
    if not ttype:
        die(f"new needs --type: one of {', '.join(TYPES)} (ask the user which one it is)", 2)
    mo = model_opts(args, ttype, task)
    if not os.path.isdir(folder):
        die(f"no such folder: {folder}", 2)
    nr = cfg()["note_root"]
    project = folder if nr in ("git", "folder", "") else notes_home(folder)
    os.makedirs(project, exist_ok=True)
    base = notes_dir(project)
    os.makedirs(base, exist_ok=True)
    ensure_gitignored(project)
    with notes_lock(base):
        d, i = os.path.join(base, slug(job)), 2
        while os.path.exists(d):
            d = os.path.join(base, f"{slug(job)}-{i}")
            i += 1
        os.makedirs(d)
        p = os.path.join(d, "NOTE.md")
        write_atomic(p, new_note_text(job, folder, task, status="working", ttype=ttype,
                                      section=opt(args, "--section") or "", **mo))
        ensure_codes(base)
        claim(Note(p))
        write_index(project)
    print(p)
    # stderr, so `p=$(flow new ...)` still gets only the path. This chat keeps its own model;
    # the pick is for chats flow.py opens on this note (a relay).
    print(pick_line(dict(mo, type=ttype), p) + " (This chat keeps its model; a relay starts with this.)", file=sys.stderr)


def claim(n):
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    tab = current_tab()
    kw = {"session": sid} if sid else {}
    if tab:
        kw["iterm"] = tab
    if n["status"] in ("pending", ""):
        kw["status"] = "working"
    n.set(**kw)
    n.save()


def cmd_claim(args):
    if not args:
        die("usage: claim <note>", 2)
    with notes_lock(args[0]):
        n = Note(args[0])
        if n["status"] == "done":
            die("this note is already done: nothing to do", 1)
        claim(n)
        write_index(n.project())
    print(f"CLAIMED {n.title()} ({n['status']})")
    sec = n.root()["section"] or n["section"]
    if sec:
        # flow.py cannot reach the app: the chat files itself (desktop app only; skip elsewhere).
        print(f"SIDEBAR SECTION: {sec}. Desktop app: file this chat with mcp__ccd_sidebar__move_sessions "
              f'(session_ids ["self"], section_id "{sec}"); if that fails or there is no sidebar, skip it.')
    if n["status"] == "waiting":
        oc = n.open_children()
        if oc:
            print(f"Waiting on subtasks: {', '.join((c.label() + ' ' + c.name) for c in oc)}")
    # What the chat needs from its note, so it doesn't have to read the whole file.
    parts = [("Task", n.section("Task")), ("Gist in", n.section("Gist in")),
             ("Handoff", n.section("Handoff"))]
    if n.children():
        parts.append(("Children's results", n.section("Children's results")))
    for name, text in parts:
        if text:
            print(f"\n## {name}\n{text}")


def cmd_add(args):
    if len(args) < 2:
        die(f"usage: add <note> <subtask name> [--type {TYPE_LIST}] [--task TEXT] "
            "[--blocked-by N[,N]] [--size S|M|L] [--model M] [--effort E]", 2)
    task = opt(args, "--task")
    blocked_raw = opt(args, "--blocked-by")
    raw = opt(args, "--type")
    ttype = task_type(raw)
    if raw and not ttype:
        die(f"--type must be one of {', '.join(TYPES)}", 2)
    with notes_lock(args[0]):
        n, name = Note(args[0]), args[1]
        if n["status"] == "done" and ttype in ("", "feature"):
            # A finished note never reopens: it only takes a fix, an improvement or another
            # non-feature type, which runs, rolls its Result up into it, and leaves it done
            # (and its ancestors untouched).
            die("that note is done: it takes only a fix, an improvement or another non-feature type "
                "(add --type fix, --type improve, --type docs ...)", 1)
        # No --type: a subtask is part of its job, so it takes the root's type
        # (a feature's subtasks are 'feat:'). Older roots with no type give no prefix.
        lab = n.label()
        if lab and len(lab.split(".")) >= MAX_DEPTH:
            die(f"{n.code() or lab} is already at the deepest level ({MAX_DEPTH} below the job: 1, 1.1, 1.1.1). "
                "No subtask goes below it: do this work inside that note's chat as to-do items "
                "(or, if it is a fix to finished work, add it on the parent note).", 1)
        ttype = ttype or n.root().ttype()
        mo = model_opts(args, ttype, task)
        nums = [int(os.path.basename(c.dir).split("-", 1)[0]) for c in n.children()]
        num = (max(nums) + 1) if nums else 1
        blocked = blocked_by(blocked_raw, nums)
        d = os.path.join(n.dir, f"{num}-{slug(name)}")
        os.makedirs(d)
        p = os.path.join(d, "NOTE.md")
        write_atomic(p, new_note_text(name, n.where(), task, ttype=ttype, blocked_by=blocked,
                                      section=n["section"], **mo))
        Note(p).save()  # writes its code (A1.2) into the header
        n.set()
        n.save()
    print(p)
    print(pick_line(dict(mo, type=ttype), p), file=sys.stderr)  # stderr: `c=$(flow add ...)` gets only the path


def blocked_by(raw, have):
    """--blocked-by '1,2' -> '1,2': numbers of earlier subtasks of the same note (all run
    before it, in order, so a blocker is always done first)."""
    items = [x for x in re.split(r"[,\s]+", raw or "") if x]
    if not all(x.isdigit() and int(x) in have for x in items):
        die("--blocked-by takes the numbers of earlier subtasks of this note: "
            + (", ".join(str(x) for x in sorted(have)) or "it has none yet"), 2)
    return ",".join(str(x) for x in sorted({int(x) for x in items}))


def delivers(n):
    """What a subtask delivers, for split's list: its done-when, else its Task's first line."""
    task = n.section("Task").replace(DONE_ASK, "")
    m = re.search(r"\bdone when\b[:\s]*(.+)", task, re.I | re.S)
    return (first_line(m.group(1)) if m else "") or first_line(task) or "(no Task yet)"


def subtask_list(n):
    """The numbered list split prints: code and name, what it delivers, blocked by, status."""
    rows = []
    for i, c in enumerate(n.children(), 1):
        codes = []
        for b in [x for x in c["blocked_by"].split(",") if x.strip()]:
            hit = next((x for x in n.children() if x.label().rsplit(".", 1)[-1] == b.strip()), None)
            codes.append(hit.code() or hit.label() if hit else b)
        rows.append(f"  {i}. {c.title()} ({c['status'] or 'pending'})\n"
                    f"     delivers: {delivers(c)}\n"
                    f"     blocked by: {', '.join(codes) or 'nothing'}")
    return "\n".join(rows)


def cmd_section(args):
    """Show or set the sidebar section a job's chats are filed under (stored on the job root)."""
    if not args:
        die("usage: section <note> [<section id> | --clear]", 2)
    with notes_lock(args[0]):
        n = Note(args[0])
        r = n.root()
        if len(args) > 1:
            r.set(section="" if args[1] == "--clear" else args[1])
            r.save()
    print(r["section"] or "(none)")


def cmd_model(args):
    """Show or change the model and effort a note's next chat starts with."""
    usage = ("usage: model <note> [opus|sonnet|haiku|claude-...] [low|medium|high|xhigh|max] "
             "| model <note> suggested | model <note> --json")
    if not args:
        die(usage, 2)
    as_json = "--json" in args
    words = [a.lower() for a in args[1:] if a != "--json"]
    with notes_lock(args[0]):
        n = Note(args[0])
        if words:
            if n["status"] == "done":
                die("this note is done: no chat will open on it", 1)
            if words in (["suggested"], ["--clear"], ["clear"]):
                n.set(model="", effort="")
            else:
                model = next((w for w in words if valid_model(w)), "")
                effort = next((w for w in words if w in EFFORTS), "")
                bad = [w for w in words if w not in (model, effort)]
                if bad or not (model or effort):
                    die(f"not a model or effort: {' '.join(bad) or '(none)'}\n{usage}", 2)
                if model:
                    n.set(model=model)
                if effort:
                    n.set(effort=effort)
                elif model and model != n["model"]:
                    n.set(effort="")  # a new model alone: its own suggested or medium effort
            n.save()
            log(f"model {n.title()}: {n['model'] or '-'} {n['effort'] or '-'}")
    model, effort, how = note_pick(n.meta)
    if as_json:
        sm, se, why = parse_suggested(n["suggested"])
        print(json.dumps({"model": model, "effort": effort, "how": how, "text": pick_text(model, effort),
                          "suggested": {"model": sm, "effort": se, "why": why,
                                        "text": pick_text(sm, se)}}))
        return
    print(f"{n.title()}: {pick_line(n.meta)}")
    if words and n["status"] in ("working", "waiting") and n["session"]:
        print("Its chat is already open and keeps its model; the next chat on this note "
              "(a relay) starts with this.")


def cmd_split(args):
    if not args:
        die("usage: split <note>", 2)
    if "--rollup" in args:
        die("--rollup is gone: flow.py always rolls the results up itself. Joining work (wire the "
            "parts together, a final check) is a last subtask: flow add it", 2)
    with notes_lock(args[0]):
        n = Note(args[0])
        nxt = next((c for c in n.children() if c["status"] != "done"), None)
        if not nxt:
            die("no open subtasks: add one first with: flow.py add <note> <name>", 1)
        if any(c["status"] in ("working", "waiting") for c in n.children()):
            die("a subtask is already running; only one runs at a time", 1)
        done = n["status"] == "done"
        if not done:
            n.set(status="waiting")
            n.save()
        write_index(n.project())
        print(f"SUBTASKS of {n.title()}, run in this order, one at a time:\n{subtask_list(n)}")
        go_next(nxt)
    if auto_on(n):
        return
    if done:
        print(f"STARTED: {nxt.title()} runs on {n.title()}, which stays done (it is not "
              "woken; the result rolls up into its note).")
        return
    print(f"WAITING: {n.title()} now waits for its subtasks; when they are done, flow.py rolls "
          "them up into this note by itself (joining work, if any, is the last subtask). This "
          "chat is not woken: stop here. A later follow-up typed here becomes a new subtask "
          "(flow add + flow split).")


def first_line(text):
    for line in text.splitlines():
        line = line.strip().lstrip("-*# ").strip()
        if line:
            return line[:200]
    return ""


def auto_result(n):
    """The Result flow.py writes for a parent it rolls up by itself. Children's results already
    has one line and a link per subtask, so this does not restate them."""
    kids = n.children()
    return (f"Done in {len(kids)} subtasks: {'; '.join(c.name for c in kids)}. "
            "Each one's result and note are listed under Children's results.")


def child_line(p, n):
    """<n>'s line under its parent's Children's results: an index (first line of its Result
    and a link to its note), never the whole Result restated."""
    rel = os.path.relpath(n.path, p.dir).replace(os.sep, "/")
    return f"- {n.code() or n.label()} {n.name}: {first_line(n.section('Result')) or '(no result)'} ([note]({rel}))"


def auto_on(n):
    """True while <n>'s job runs hands-off (`flow auto <note> on`)."""
    return n.root()["auto"] == "on"


def go_next(n):
    """The next subtask: a new chat, or this same chat while the job runs hands-off."""
    if auto_on(n):
        print(f"HANDS-OFF: go on in this chat, open no new one. Next: run `flow claim \"{n.path}\"`")
    else:
        open_session(n, "start")


def cmd_auto(args):
    if len(args) != 2 or args[1] not in ("on", "off"):
        die("usage: auto <note> on|off", 2)
    with notes_lock(args[0]):
        r = Note(args[0]).root()
        r.set(auto=args[1])
        r.save()
    print(f"HANDS-OFF {args[1]} for {r.title()}")


def finish_note(n):
    """Mark <n> done (checks done by the caller), roll its Result up into the parent, then go
    on: start the next subtask, roll the parent up (flow.py, no model call), or report the job
    complete. Never wakes a parent's old chat."""
    # Gist out ends with a skills line, even when the chat left it empty: the next step and
    # the parent's roll-up read it. Empty is allowed (not every step has news for the next).
    gist = n.section("Gist out")
    fixed, added = with_skills(gist)
    if fixed != gist:
        n.replace("Gist out", fixed)
    if added:
        print(f"GIST OUT of {n.title()} had no 'Suggested skills:' line, so '{NONE_NAMED}' was added.")
    n.set(status="done")
    n.save()
    p = n.parent()
    if p is None:
        write_index(n.project())
        if auto_on(n):
            n.set(auto="off")
            n.save()
        print(f"JOB COMPLETE: {n.name}. The whole job is in {n.path}")
        return
    lab = n.label()
    p.replace("Children's results", (p.section("Children's results") + "\n" + child_line(p, n)).strip())
    p.set()
    p.save()
    nxt = next((c for c in p.children() if c["status"] != "done"), None)
    write_index(n.project())
    if nxt:
        gist = n.section("Gist out")
        if gist:
            nxt.append("Gist in", f"From {lab} {n.name}:\n{gist}")
            nxt.save()
        go_next(nxt)
    elif p["status"] == "done":
        # A fix or improvement on a finished note: it stays done, its chat is not woken.
        print(f"ROLLED UP into {p.title()}, which stays done (not woken).")
    else:
        # flow.py rolls the parent up itself, with no model call.
        if not p.section("Result"):
            p.append("Result", auto_result(p))
        if not p.section("Gist out"):
            gist = n.section("Gist out")
            if gist:
                p.append("Gist out", gist)
        p.save()
        print(f"ROLLED UP {p.title()} by flow.py (no chat woken)")
        finish_note(p)


def cmd_finish(args):
    if not args:
        die("usage: finish <note>", 2)
    no_retire = "--no-retire" in args
    with notes_lock(args[0]):
        n = Note(args[0])
        if n["status"] == "done":
            die("already done", 1)
        oc = n.open_children()
        if oc:
            die("refused: these subtasks are not done yet: "
                + ", ".join(f"{c.label()} {c.name} ({c['status']})" for c in oc), 1)
        if not n.section("Result"):
            die("refused: write the Result section of the note first", 1)
        me = n["session"]
        finish_note(n)
    if not no_retire and not auto_on(Note(args[0])) and me and me == os.environ.get("CLAUDE_CODE_SESSION_ID"):
        print(keep_step())


REPLACED = ("Result", "Gist out")  # flow write replaces these; every other section is added to
# Handoff and Gist out end with the skills the next chat should load (e.g. tdd, code-review).
SKILLS_LINE = re.compile(r"Suggested skills:", re.I)
NONE_NAMED = "Suggested skills: none named"


def with_skills(text):
    """(<text> ending in a 'Suggested skills:' line, True when 'none named' had to be added).
    A skills line already there, even run on at the end of the last line, is kept and not
    added again; a run-on one is moved to a line of its own."""
    text = text.strip()
    if SKILLS_LINE.search(text):
        return re.sub(r"(?<=\S)[ \t]+(Suggested skills:[^\n]*)\Z", r"\n\1", text, flags=re.I), False
    return (text + "\n" if text else "") + NONE_NAMED, True


def cmd_write(args):
    """Write a section of a note without the chat reading the whole note first."""
    if len(args) < 2:
        die("usage: write <note> <section> [text]   (no text: read it from stdin)", 2)
    name = args[1]
    if name not in SECTIONS or name in ("Gist in", "Children's results"):
        die("section must be one of: Task, Work, Result, Gist out, Handoff", 2)
    text = " ".join(args[2:]) if len(args) > 2 and args[2] != "-" else sys.stdin.read()
    if not text.strip():
        die("nothing to write", 2)
    hint, added = "", False
    if name in ("Handoff", "Gist out"):
        text, added = with_skills(text)
    if added:
        hint = (" (it had no 'Suggested skills:' line, so 'none named' was added; name the skills "
                "the next chat should load, e.g. tdd, code-review)")
    with notes_lock(args[0]):
        n = Note(args[0])
        if name == "Task" and DONE_WHEN.search(text):
            n.body = n.body.replace(DONE_ASK + "\n", "").replace(DONE_ASK, "")
        (n.replace if name in REPLACED else n.append)(name, text)
        n.set()
        n.save()
    print(f"WROTE {name} of {n.title()}{hint}")


RELAY_MARK = "<!-- relayed from"


def fresh_handoff(n):
    """True when the Handoff has text after the last relay mark (or was never relayed)."""
    m = re.search(r"^## Handoff\n(.*?)(?=^## |\Z)", n.body, re.S | re.M)
    text = m.group(1) if m else ""
    i = text.rfind(RELAY_MARK)
    if i < 0:
        return True
    return bool(re.sub(r"<!--.*?-->", "", text[i:], flags=re.S).strip())


def cmd_relay(args):
    if not args:
        die("usage: relay <note>", 2)
    no_retire = "--no-retire" in args
    with notes_lock(args[0]):
        relay_note(Note(args[0]), me="" if no_retire else os.environ.get("CLAUDE_CODE_SESSION_ID", ""))


def find_transcript(sid):
    """The chat's transcript: <config dir>/projects/*/<sid>.jsonl, or ''."""
    if os.environ.get("FLOW_TRANSCRIPT"):  # tests
        return os.environ["FLOW_TRANSCRIPT"]
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", sid or ""):
        return ""
    hits = glob.glob(os.path.join(CONFIG, "projects", "*", f"{sid}.jsonl"))
    return hits[0] if hits else ""


def cmd_meter(args):
    """JSON for the band's context meter: tokens, last model call (epoch ms), cache TTL (s),
    the soft (limit) and hard hand-off limits and the cold-chat size (tokens), and whether the
    chat owns a note."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    cwd = opt(args, "--cwd") or os.getcwd()
    tokens, when, ttl, _ = last_turn(find_transcript(sid))
    note = find_note_for_session(cwd, sid)
    soft, hard = limits(cwd)
    print(json.dumps({"tokens": tokens, "when": int(when * 1000), "ttl": ttl, "limit": soft, "hard": hard,
                      "cold": to_tokens(cfg().get("cold_handoff") or 0),
                      "note": bool(note), "closed": bool(note and (note["status"] == "done" or note.open_children()))}))


def cmd_log(args):
    """Append a line to flow.log (the band's keep-warm pings use it)."""
    log(" ".join(args)[:300])


def cmd_handoff(args):
    """Hand this chat off now, with no model call: the same path as the token-limit relay.
    Writes a Handoff section into the chat's note (a chat with no note gets one first), then
    relays. The Stop hook's model-written Handoff and `relay` are unchanged."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    cwd = opt(args, "--cwd") or os.getcwd()
    if not sid:
        die("handoff: no CLAUDE_CODE_SESSION_ID (run it from the chat's band or /handoff)", 2)
    note = find_note_for_session(cwd, sid)
    if note is None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cmd_new([project_root(cwd), f"Chat {sid[:8]}", "--type", "other", "--task",
                     "A chat that was handed off without a job; continue its work from the Handoff."])
        note = find_note_for_session(cwd, sid)
        if note is None:
            die("handoff: could not create a note for this chat", 1)
    if note["status"] == "done" or note.open_children():
        die("handoff refused: this note is done or has open subtasks (live branches); the chat stays", 1)
    tokens, when, ttl, last = last_turn(find_transcript(sid))
    why = (f"idle {int((time.time() - when) // 60)} min, its cache cold" if when and time.time() - when >= ttl
           else "handed off by the user")
    quote = "\n".join("> " + x for x in last[:1500].splitlines())
    handoff = (f"Handoff by flow.py at {now()} (no model call): the previous chat ({tokens // 1000}K, {why}) "
               "is retired. Continue from Work and Result above; the user sends the next message here."
               + (f" The previous chat's last reply:\n{quote}" if quote else ""))
    log(f"handoff {sid[:8]} {tokens // 1000}K ({why})")
    with notes_lock(note.path):
        n = Note(note.path)
        n.append("Handoff", handoff)
        n.save()
        relay_note(n, me=sid)


def relay_note(n, me=""):
    """Hand <n> over to a fresh session; retire the old chat when it is <me> (this chat)."""
    if n["status"] == "done":
        die("this note is done: nothing to relay", 1)
    if n.open_children():
        die("refused: this session has open subtasks (live branches); it stays", 1)
    if not n.section("Handoff"):
        die("refused: write the Handoff section of the note first", 1)
    if not fresh_handoff(n):
        die("refused: the Handoff is still the previous session's; add this session's own "
            "Handoff (where the work stands now, the next step) below it, then relay again", 1)
    old, old_tab = n["session"], n["iterm"]
    kw = {"status": "working"}
    if old:
        prev = [x for x in n["handovers"].split(",") if x.strip()]
        if old not in prev:
            kw["handovers"] = ",".join(prev + [old])
    n.set(**kw)
    n.append("Handoff", f"{RELAY_MARK} {old or '?'} at {now()} -->")
    n.save()
    if old:
        log(f"relay {n.title()}: handed over from {old}")
    open_session(n, "relay")
    write_index(n.project())
    if old and old == me:
        retire(old, old_tab, auto_exit=True)


def cmd_retire(args):
    me = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    sid = args[0] if args else me
    retire(sid, current_tab() if sid == me else "", auto_exit=True)


def desktop_dirs():
    """Where the desktop app keeps its Claude Code chats, on this platform."""
    if IS_MAC:
        base = os.path.join(HOME, "Library", "Application Support", "Claude")
    elif IS_WIN:
        base = os.path.join(os.environ.get("APPDATA", ""), "Claude")
    else:
        base = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "Claude")
    if os.environ.get("FLOW_DESKTOP_DIR"):
        return [os.path.join(os.environ["FLOW_DESKTOP_DIR"], "claude-code-sessions")]
    # A second copy of the app (e.g. "Claude Work" run with --user-data-dir=.../Claude-Work)
    # keeps its chats in a sibling folder; look there too.
    parent, name = os.path.dirname(base), os.path.basename(base)
    out = [os.path.join(base, "claude-code-sessions")]
    with contextlib.suppress(OSError):
        for e in sorted(os.scandir(parent), key=lambda e: e.name):
            d = os.path.join(e.path, "claude-code-sessions")
            if e.name.startswith(name + "-") and os.path.isdir(d) and d not in out:
                out.append(d)
    return out


def desktop_session(sid):
    """The desktop app's id (local_<uuid>) for CLI session <sid>, or '' when it has none."""
    import glob
    best, best_t = "", -1
    for d in desktop_dirs():
        for f in glob.glob(os.path.join(glob.escape(d), "*", "*", "local_*.json")):
            try:
                with open(f) as fh:
                    data = json.load(fh)
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or sid not in (data.get("cliSessionId"),
                                                         data.get("lastAssistantCliSessionId")):
                continue
            t = data.get("lastActivityAt") or 0
            if isinstance(t, (int, float)) and t > best_t and not data.get("isArchived"):
                best, best_t = str(data.get("sessionId") or os.path.basename(f)[:-5]), t
    return best


def startable(n, parent=None):
    """'' when note <n> may be started by hand now, else why not."""
    if n["status"] != "pending":
        return f"it is {n['status'] or 'not pending'}"
    if n["session"]:
        return "a chat was already opened for it"
    parent = parent or n.parent()
    if not parent:
        return "it is a job's root note"
    if parent["status"] not in ("waiting", "done"):
        return "its parent is not waiting on subtasks (split it first)"
    kids = parent.children()
    if any(c["status"] in ("working", "waiting") for c in kids):
        return "another subtask is running; only one runs at a time"
    nxt = next((c for c in kids if c["status"] != "done"), None)
    if not nxt or nxt.path != n.path:
        return "an earlier subtask is not done yet"
    return ""


def cmd_start(args):
    """The job tree pane's Start chat: start the next pending subtask by hand."""
    global FORCE_TERMINAL, NO_OFFER
    if not args or args[0].startswith("--"):
        die("usage: start <note> [--terminal | --desktop]", 2)
    desk = "--desktop" in args
    FORCE_TERMINAL = "--terminal" in args
    NO_OFFER = True
    with notes_lock(args[0]):
        n = Note(args[0])
        why = startable(n)
        if why:
            die(f"can't start {n.title()}: {why}", 1)
        folder = n.where()
        if not desk and mode(folder) == "terminal":
            with contextlib.redirect_stdout(io.StringIO()) as out:
                ok = open_session(n, "start")
            if ok:
                print(out.getvalue(), end="")
                return
        model, effort, how = note_pick(n.meta)
        prompt = start_prompt(n, "start", model, effort)
    model, effort, how = note_pick(n.meta)
    adv = advisor_for(model, n.meta.get("type", "")) if cfg()["router"] else ""
    step = {"title": n.title(), "name": n.session_name(), "folder": folder, "prompt": prompt}
    if model:
        step.update(model=model, effort=effort, how=how, advisor=adv)
    print("STEP " + json.dumps(step))
    one = prompt.replace("\n", " ")
    print(f"MANUAL STEP for the user: start a new Claude chat in {folder} and send: {one}\n"
          + (f"(The chat switches itself to {pick_text(model, effort)} first, only if it isn't already on it; approve if the app asks.)\n" if model else "")
          + (f"MANUAL: then type /advisor {adv} in that chat (the app cannot turn the advisor on by itself).\n" if adv else "")
          + f"(In a terminal: cd {sq(folder)} && claude --name {sq(n.session_name())}{pick_flags(n.meta)} {sq(one)})")
    sys.exit(3)


def cmd_goto(args):
    """Focus a chat's tab, or resume it in a new tab (terminal); else print how to resume it."""
    if not args:
        die("usage: goto <note | session-id>", 2)
    desk = "--desktop" in args
    args = [x for x in args if x != "--desktop"]
    if not args:
        die("usage: goto <note | session-id> [--desktop]", 2)
    a = args[0]
    if re.fullmatch(r"[0-9a-fA-F-]{36}", a):
        sid, ref, folder = a, "", os.getcwd()
        n = find_note_for_session(os.getcwd(), sid)
        if n:
            ref, folder = n["iterm"], n.where()
    else:
        n = Note(a)
        sid, ref, folder = n["session"], n["iterm"], n.where()
    if not sid:
        die("that note has no session yet: start it with split or finish", 1)
    term = not desk and os.environ.get("FLOW_MANUAL") != "1" and not protected(folder) \
        and opener() != "print" and not IS_WIN
    if term and ref and pid_of(sid) and focus_tab(ref):
        print(f"FOCUSED {sid}")
        return
    if term and not pid_of(sid):
        tab = open_tab(folder, f"claude --resume {sid}")
        if tab:
            if n and not DRY:
                with notes_lock(n.path):
                    m = Note(n.path)
                    m.set(iterm=tab)
                    m.save()
            print(f"RESUMED {sid} in a new {opener()} tab")
            return
    local = desktop_session(sid)
    if local:
        print(f"OPEN claude://code/continue?session={local}")
        return
    print(f"MANUAL STEP for the user: open that chat: cd {sq(folder)} && claude --resume {sid}")
    sys.exit(3)


def pending_file(sid):
    return os.path.join(PENDING, f"{sid}.json")


def mark_step(sid, step_id, **change):
    """Update one step in a chat's pending file (the band reads it)."""
    p = pending_file(sid)
    with file_lock(p + ".lock"):
        try:
            with open(p) as f:
                data = json.load(f)
        except Exception:
            return
        for s in data.get("steps", []):
            if isinstance(s, dict) and s.get("id") == step_id:
                s.update(change)
        write_atomic(p, json.dumps(data, indent=1))


def cmd_open_step(args):
    """The band's Start button in a terminal: one opener, the same as split and finish."""
    global FORCE_TERMINAL, NO_OFFER
    if not args:
        die("usage: open-step <step-id> [--session <id>]", 2)
    step_id = args[0]
    sid = opt(args, "--session") or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        die("no session id: pass --session <id>", 2)
    try:
        with open(pending_file(sid)) as f:
            steps = json.load(f).get("steps", [])
    except (OSError, ValueError):
        die(f"no saved steps for session {sid}", 1)
    step = next((s for s in steps if isinstance(s, dict) and s.get("id") == step_id), None)
    if not step:
        die(f"no step {step_id!r} for session {sid}", 1)
    kind, note_path = step.get("kind"), step.get("note", "")
    if kind != "start" or not note_path or not os.path.isfile(note_path):
        die(f"step {step_id} can't be opened (kind {kind!r}, note {note_path or 'none'})", 1)
    FORCE_TERMINAL = NO_OFFER = True
    one = (step.get("prompt") or "").replace("\n", " ")
    folder = step.get("folder") or os.getcwd()
    with notes_lock(note_path):
        n = Note(note_path)
        folder = n.where()
        if n["status"] != "pending":
            if not DRY:
                mark_step(sid, step_id, done=True, status=f"already started ({n['status']})")
            print(f"ALREADY {n.title()} is {n['status']}; nothing to open")
            return
        if mode(folder) != "terminal":
            cmd = f"cd {sq(folder)} && claude --name {sq(n.session_name())}{pick_flags(n.meta)} {sq(one)}"
            print(f"MANUAL STEP for the user: run this in a terminal:\n  {cmd}")
            sys.exit(3)
        ok = open_session(n, "start")
    if not ok:
        sys.exit(3)
    if not DRY:
        mark_step(sid, step_id, done=True, status="opened")
