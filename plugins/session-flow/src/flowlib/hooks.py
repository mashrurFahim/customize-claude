"""Token limits, the context meter and the Stop and title hooks."""

# ---------- tokens ----------

def limits(cwd=""):
    """(soft, hard) limits in tokens. Soft: FLOW_TOKENS, else the deepest folder_limits entry
    for cwd, else soft_limit. Hard: hard_limit, moved by as much as the soft limit moved (the
    gap stays); a soft limit at or above hard_limit gets a hard one 50K above it. Each is typed in thousands (250 = 250K); 10000 or
    more is read as raw tokens."""
    c = cfg()
    base_soft = to_tokens(c["soft_limit"])
    base_hard = to_tokens(c["hard_limit"])
    if base_hard <= base_soft:  # soft raised to or past the hard limit: keep a gap above it
        base_hard = base_soft + 50_000
    soft = base_soft
    env = os.environ.get("FLOW_TOKENS", "").strip().upper().rstrip("K")
    with contextlib.suppress(ValueError):
        if env and float(env) > 0:
            soft = to_tokens(env)
            env = "used"
    if env != "used":
        best, best_len = None, -1
        for folder, n in (c.get("folder_limits") or {}).items():
            f = expand(folder)
            if cwd and under(cwd, f) and len(f) > best_len:
                best, best_len = n, len(f)
        if best is not None:
            soft = to_tokens(best)
    return soft, max(base_hard + soft - base_soft, soft + 1)


def context_tokens(transcript):
    """Context size after the last model call: its input, cache reads and cache writes."""
    try:
        size = os.path.getsize(transcript)
        with open(transcript, "rb") as f:
            f.seek(max(0, size - 2_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return 0
    for line in reversed(lines):
        if '"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("isSidechain"):
            continue
        u = (d.get("message") or {}).get("usage")
        if u:
            return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                    + u.get("cache_creation_input_tokens", 0))
    return 0


def last_turn(transcript):
    """(context tokens, time of the last model call as epoch seconds, cache TTL in seconds,
    the last reply's text) of a chat's main thread; (0, 0, 0, "") when unknown."""
    try:
        size = os.path.getsize(transcript)
        with open(transcript, "rb") as f:
            f.seek(max(0, size - 2_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return 0, 0, 0, ""
    tokens, when, ttl, text = 0, 0.0, 0, ""
    for line in reversed(lines):
        if '"usage"' not in line and not (tokens and not text and '"assistant"' in line):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("isSidechain") or d.get("type") != "assistant":
            continue
        m = d.get("message") or {}
        u = m.get("usage") or {}
        if not tokens and u:
            tokens = (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                      + u.get("cache_creation_input_tokens", 0))
            with contextlib.suppress(Exception):
                when = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
        cc = u.get("cache_creation") or {}
        if not ttl and (cc.get("ephemeral_1h_input_tokens") or cc.get("ephemeral_5m_input_tokens")):
            ttl = 3600 if cc.get("ephemeral_1h_input_tokens") else 300
        if not text:
            parts = [b.get("text", "") for b in m.get("content") or []
                     if isinstance(b, dict) and b.get("type") == "text"]
            text = "\n".join(x for x in parts if x).strip()
        if tokens and ttl and text:
            break
    return tokens, when, ttl or 300, text


def hook_stop():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if data.get("stop_hook_active"):
        return
    sid = data.get("session_id", "")
    cwd = data.get("cwd") or os.getcwd()
    tokens = context_tokens(data.get("transcript_path", ""))
    soft, hard = limits(cwd)
    if tokens < soft or not sid:
        return
    hard_now = tokens >= hard
    # One nudge per limit: the soft one, then (if the chat goes on) the hard one.
    marker = os.path.join(MARKERS, sid + ("-hard" if hard_now else ""))
    if os.path.exists(marker):
        return
    note = find_note_for_session(cwd, sid)
    if note and note.root()["auto"] == "on":
        return  # hands-off run: one chat, the app compacts it
    if note and note.open_children():
        return  # live branches: this session waits for its subtasks, no handoff
    if note and note["status"] == "done":
        return  # finished: nothing to hand off
    os.makedirs(MARKERS, exist_ok=True)
    open(marker, "w").close()
    k = f"{tokens // 1000}K"
    py = "python" if IS_WIN else "python3"
    if hard_now:
        when = (f"past the hard limit ({k_str(hard)}). Hand off now, even in the middle of a step "
                "(say in the Handoff exactly where the step stands)")
    else:
        when = (f"past the soft limit ({k_str(soft)}). Finish the step you are on (start no new "
                f"one), then hand off at that clean point; if you are between steps, hand off now. "
                f"At {k_str(hard)} you must hand off mid-step")
    when += (". Exception: if the whole task is nearly done (only a few small steps left), do not "
             "hand off, finish it in this chat")
    if note:
        reason = (f"session-flow: this chat is at {k} tokens, {when}. As the session-flow skill says "
                  f"under 'Token limit': write the Handoff section of {note.path} (where it stands, "
                  f"the exact next step, a 'Suggested skills:' line), then run: "
                  f"{py} \"{SELF}\" relay \"{note.path}\"")
    else:
        reason = (f"session-flow: this chat is at {k} tokens, {when}. It is not in a session-flow "
                  f"job: follow the skill's 'Token limit' step for a chat with no note (start a job "
                  f"for it, write its Handoff, then relay).")
    print(json.dumps({"decision": "block", "reason": reason}))


TITLED = os.path.join(STATE, "titled")
NOTE_IN_PROMPT = re.compile(r"Run the session-flow skill\. Your note: (\S+NOTE\.md)")


def hook_title():
    """SessionStart / UserPromptSubmit hook: name a chat that owns a note 'feat[A1]: <job>' (or
    fix[A1.2]:, docs[B1]: ...). On UserPromptSubmit only when the prompt names the note, or once per chat, so a
    name the user gives the chat later is kept."""
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    event = data.get("hook_event_name") or "SessionStart"
    sid = data.get("session_id", "")
    cwd = data.get("cwd") or os.getcwd()
    note, named = None, False
    m = NOTE_IN_PROMPT.search(data.get("prompt") or "")
    if m and os.path.isfile(m.group(1)):
        with contextlib.suppress(Exception, SystemExit):
            note, named = Note(m.group(1)), True
    if note is None:
        note = find_note_for_session(cwd, sid)
    if note is None:
        return
    marker = os.path.join(TITLED, sid) if re.fullmatch(r"[0-9a-fA-F-]{36}", sid or "") else ""
    if event == "UserPromptSubmit" and not named and (not marker or os.path.exists(marker)):
        return
    if marker:
        os.makedirs(TITLED, exist_ok=True)
        open(marker, "w").close()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                             "sessionTitle": note.session_name()}}))


def safe_title_hook():
    """A title hook must never fail the chat: any error means no title this time."""
    try:
        hook_title()
    except (Exception, SystemExit) as e:
        log(f"hook-title error: {e!r}")


def safe_hook():
    """A Stop hook must never fail the chat: any error means no handoff this time."""
    try:
        hook_stop()
    except (Exception, SystemExit) as e:
        log(f"hook-stop error: {e!r}")
