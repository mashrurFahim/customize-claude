"""Model router: suggests a model and effort per note from its type and size."""

# ---------- model router: it suggests, the user picks ----------
# Each note gets a suggested model and effort from its type and size ("suggested:" header).
# A pick (`flow add --model/--effort`, `flow model`, the band or the pane) goes in "model:" and
# "effort:" and wins. A chat flow.py opens on the note (start, relay) starts with the pick, else
# the suggestion. Opus is always suggested at medium effort: a bigger task gets Opus instead of
# Sonnet, never a higher Opus effort (high is the user's pick to make).

MODELS = {"opus": "Opus 5.6", "sonnet": "Sonnet 5.6", "haiku": "Haiku 5.5"}
SIZES = ("S", "M", "L")
_BUILD = (("haiku", "medium"), ("opus", "medium"), ("opus", "medium"))
ROUTES = {  # type -> (S, M, L)
    **{t: _BUILD for t in ("feature", "enhance", "improve", "fix", "refactor", "perf", "other", "")},  # BUILDING
    **{t: (("haiku", "medium"), ("haiku", "medium"), ("sonnet", "medium")) for t in ("docs", "style", "chore", "ci", "build")},
    "test": (("haiku", "medium"), ("sonnet", "medium"), ("opus", "medium")),
    "revert": (("haiku", "low"), ("sonnet", "low"), ("sonnet", "medium")),
}
# Three roles: Opus plans (root chats, design, big work); Sonnet builds code with Opus as its
# advisor; Haiku does chores, docs, style, build, ci and every size-S step, and runs the
# subagents of a flow chat. A Haiku chat gets no advisor (a cheap step is not worth the call).
CODE_TYPES = ("feature", "fix", "refactor", "perf", "test")
ADVISOR = "opus"
SUBAGENT_MODEL = "haiku"
DESIGN_ROUTE = ("opus", "medium")  # a design, architecture or audit step, of a building type
DESIGN_WORDS = re.compile(r"\b(design|architecture|architect|audit)\b", re.I)
BIG_WORDS = re.compile(r"\b(design|architect\w*|debug\w*|security|secure|investigat\w*|unclear|audit|"
                       r"migrat\w*|root cause|race condition|several modules)\b", re.I)
SMALL_WORDS = re.compile(r"\b(rename|typo|one[- ]line|a few lines|tiny|small|bump|wording|spelling|"
                         r"comment)\b", re.I)


DESIGN_REF = re.compile(r"\bdesign(?:\s+doc(?:ument)?s?)?\s*:?\s*(?=\S*[/\\])|"
                        r"\b(?:the|a|its|this|per)\s+design(?:\s+doc(?:ument)?s?)?\b|\bdesign\s+doc(?:ument)?s?\b",
                        re.I)  # 'Design: docs/x.md', 'the design doc': a design to read, not a design job
PARTS = re.compile(r"\((\d{1,2})\)")
DONE_WHEN = re.compile(r"\bdone when\b", re.I)
PATHLIKE = re.compile(r"\S*[/\\]\S*|\S+\.[A-Za-z0-9]{1,5}\b")


def plain_words(task):
    """The Task without paths, file names and references to a written design, so
    'Design: docs/all-in-one-design.md (read it first)' is no 'design' job."""
    return PATHLIKE.sub(" ", DESIGN_REF.sub(" ", task or ""))


def specified(task):
    """A Task that names the files to work on and says when it is done: the thinking is done,
    what is left is building it. flow add's Tasks are written this way by the parent chat."""
    return bool(PATHLIKE.search(task or "")) and bool(DONE_WHEN.search(task or ""))


BUILDING = ("feature", "enhance", "improve", "fix", "refactor", "perf", "other", "")
# A 'build' step is build tooling (deps, bundler, packaging), unless its Task asks for a part of
# the product: 'Build module 1 ...', 'Implement the login page'. 'Build the app' alone may be
# packaging, so 'app' does not count.
CODING_BUILD = re.compile(r"\b(?:build|implement|develop|create|code)\s+(?:(?!(?:for|and|of|to|in|with|from|script|config)\b)[\w'-]+\s+){0,4}?"
                          r"(?:modules?|features?|pages?|screens?|components?|forms?|endpoints?|api|"
                          r"backend|frontend|website|site|ui)\b", re.I)


def coding_build(ttype, task):
    """True for a 'build' step whose Task is really writing code."""
    return ttype == "build" and bool(CODING_BUILD.search(plain_words(task)))


def guess_size(task, ttype=""):
    """S, M or L by the work the Task asks for, not by how long it is: a long Task is usually
    a well specified one. L: words that mark hard work (debug, security, migrate ...) or 4+
    numbered parts; S: words that mark small work; else M. A building type (feature, fix ...)
    is never guessed S from shortness: terse is not small."""
    words = plain_words(task)
    n = len(words.strip())
    if BIG_WORDS.search(words) or len(set(PARTS.findall(task or ""))) >= 4:
        return "L"
    if SMALL_WORDS.search(words):
        return "S"
    if ttype in BUILDING or coding_build(ttype, task) or not n:
        return "M"
    return "S" if n < 160 else "M"


def suggest(ttype, task, size=""):
    """(model, effort, size, why) the router suggests for a note. A building Task of size M that
    is specified (files named, 'done when') goes to Sonnet: the planning was done by whoever
    wrote it; a vague one stays on Opus. A 'build' step that is really coding goes to Sonnet
    too, unless it is size S."""
    size = size if size in SIZES else guess_size(task, ttype)
    label = TYPES.get(ttype, ttype) or "task"
    if ttype in BUILDING and DESIGN_WORDS.search(plain_words(task)):
        model, effort = DESIGN_ROUTE
        return model, effort, size, f"{label}, design, {size}"
    if ttype in BUILDING and size == "M" and specified(task):
        return "sonnet", "medium", size, f"{label}, M, specified"
    if size != "S" and coding_build(ttype, task):
        return "sonnet", "medium", size, f"{label}, coding, {size}"
    model, effort = ROUTES.get(ttype, _BUILD)[SIZES.index(size)]
    return model, effort, size, f"{label}, {size}"


def model_name(model):
    """'sonnet' -> 'Sonnet 5.6'; a full id stays as it is."""
    return MODELS.get(model, model)


def advisor_for(model, ttype):
    """'opus' when a chat on this model and note type gets Opus as advisor (Sonnet on a code
    subtask), else ''."""
    return ADVISOR if model == "sonnet" and ttype in CODE_TYPES else ""


def pick_text(model, effort, advisor=""):
    """'Sonnet 5.6 · medium' ('' with no model)."""
    if not model:
        return ""
    text = f"{model_name(model)} · {effort}" if effort else model_name(model)
    return text + (f" + {model_name(advisor)} advisor" if advisor else "")


def pick_flags(meta):
    """' --model sonnet --effort medium' for a note's pick or suggestion ('' with none)."""
    model, effort, _ = note_pick(meta)
    adv = advisor_for(model, meta.get("type", "")) if cfg()["router"] else ""
    return (f" --model {sq(model)}" if model else "") + (f" --effort {sq(effort)}" if effort else "") \
        + (f" --advisor {sq(adv)}" if adv else "")


def valid_model(v):
    return v in MODELS or bool(re.match(r"^claude-[a-z0-9][a-z0-9.\-]*$", v or ""))


def suggested_header(model, effort, why):
    """The 'suggested:' header value (ASCII): 'sonnet/medium (docs, S)'."""
    return f"{model}/{effort} ({why})"


def parse_suggested(value):
    """'sonnet/medium (docs, S)' -> ('sonnet', 'medium', 'docs, S'); ('', '', '') when empty."""
    m = re.match(r"^\s*([^/\s]+)/(\S+)\s*(?:\((.*)\))?\s*$", value or "")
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
    adv = advisor_for(model, meta.get("type", ""))
    _, _, why = parse_suggested(meta.get("suggested", ""))
    change = f" Change: flow model {sq(path)} opus|sonnet|haiku [low|medium|high]" if path else ""
    if how == "picked":
        sug = parse_suggested(meta.get("suggested", ""))
        extra = f"; suggested {pick_text(sug[0], sug[1])}" if sug[0] else ""
        return f"Model: {pick_text(model, effort, adv)} (picked{extra}).{change}"
    if how == "suggested":
        return f"Suggested: {pick_text(model, effort, adv)} ({why}).{change}"
    return f"Model: Claude Code's default (router off, no pick).{change}"
