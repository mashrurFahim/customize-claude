"""Model router: suggests a model and effort per note from its role in the job."""

# ---------- model router: it suggests, the user picks ----------
# The role decides, never the words of the Task: a job's own chat plans and manages (Opus); a
# subtask does planned work (Sonnet); a subtask that itself plans or is complex is added with
# --plan (Opus). Always medium effort. Haiku never runs a chat: it is only for helper agents that
# read notes and earlier chats (SKILL.md). The suggestion goes in the "suggested:" header; a pick
# (`flow add --model/--effort`, `flow model`, the band or the pane) goes in "model:" and
# "effort:" and wins.

# The newest version of each family, for names and the desktop app's model ids. A terminal chat
# starts with the bare family name, which Claude Code resolves to the newest one itself.
MODELS = {"opus": "Opus 5.6", "sonnet": "Sonnet 5.6"}
EFFORT = "medium"
DONE_WHEN = re.compile(r"\bdone when\b", re.I)


def suggest(ttype, plans=False):
    """(model, effort, why) for a note: Opus when its chat plans, else Sonnet."""
    label = TYPES.get(ttype, ttype) or "task"
    return ("opus", EFFORT, f"{label}, plans") if plans else ("sonnet", EFFORT, label)


def model_name(model):
    """'sonnet' -> 'Sonnet 5.6'; a full id stays as it is."""
    return MODELS.get(model, model)


def pick_text(model, effort):
    """'Sonnet 5.6 · medium' ('' with no model)."""
    if not model:
        return ""
    return f"{model_name(model)} · {effort}" if effort else model_name(model)


def pick_flags(meta):
    """' --model sonnet --effort medium' for a note's pick or suggestion ('' with none)."""
    model, effort, _ = note_pick(meta)
    return (f" --model {sq(model)}" if model else "") + (f" --effort {sq(effort)}" if effort else "")


def valid_model(v):
    """opus, sonnet or a full model id; never Haiku (it runs no chats)."""
    return v in MODELS or bool(re.match(r"^claude-(?!haiku)[a-z0-9][a-z0-9.\-]*$", v or ""))


def suggested_header(model, effort, why):
    """The 'suggested:' header value (ASCII): 'sonnet/medium (docs)'."""
    return f"{model}/{effort} ({why})"


def parse_suggested(value):
    """'sonnet/medium (docs)' -> ('sonnet', 'medium', 'docs'); ('', '', '') when empty. Notes from
    before 2.3.0 may say haiku: they read as Sonnet."""
    m = re.match(r"^\s*([^/\s]+)/(\S+)\s*(?:\((.*)\))?\s*$", value or "")
    if m and m.group(1) == "haiku":
        return "sonnet", EFFORT, m.group(3) or ""
    return (m.group(1), m.group(2), m.group(3) or "") if m else ("", "", "")


def note_pick(meta):
    """(model, effort, how) a chat on this note starts with: how is 'picked', 'suggested' or ''
    (no flag: Claude Code's default model). A picked model with no effort keeps the suggested
    effort when it is the same model, else medium."""
    sm, se, _ = parse_suggested(meta.get("suggested", "")) if cfg()["router"] else ("", "", "")
    model, effort = meta.get("model", ""), meta.get("effort", "")
    if model or effort:
        model = model or sm
        effort = effort or (se if model == sm else "medium" if model else "")
        return model, effort, "picked"
    if sm:
        return sm, se, "suggested"
    return "", "", ""


def pick_line(meta, path=""):
    """One line that says what a note's chat starts with and how to change it."""
    model, effort, how = note_pick(meta)
    _, _, why = parse_suggested(meta.get("suggested", ""))
    change = f" Change: flow model {sq(path)} opus|sonnet [low|medium|high]" if path else ""
    if how == "picked":
        sug = parse_suggested(meta.get("suggested", ""))
        extra = f"; suggested {pick_text(sug[0], sug[1])}" if sug[0] else ""
        return f"Model: {pick_text(model, effort)} (picked{extra}).{change}"
    if how == "suggested":
        return f"Suggested: {pick_text(model, effort)} ({why}).{change}"
    return f"Model: Claude Code's default (router off, no pick).{change}"
