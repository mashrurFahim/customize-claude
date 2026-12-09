"""Constants, small helpers, settings (config.json) and the notes lock."""

HOME = os.path.expanduser("~")
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")
STATE = os.path.join(CONFIG, "session-flow")
TRASH = os.path.join(STATE, "trash")
PROMPTS = os.path.join(STATE, "prompts")
REAP_QUEUE = os.path.join(STATE, "retire.tsv")
MARKERS = os.path.join(STATE, "warned")
PENDING = os.path.join(STATE, "pending")
SETTINGS = os.path.join(STATE, "config.json")
NOTES_DIR = ".session-flow-note"     # hidden: notes are local working files
OLD_NOTES_DIR = "session-flow-note"  # the name before 1.1.0; moved to NOTES_DIR on first use
SELF = os.path.abspath(__file__)
IS_MAC = sys.platform == "darwin"
IS_WIN = os.name == "nt"

DRY = os.environ.get("FLOW_DRY") == "1"
FIELDS = ["job", "type", "code", "status", "blocked_by", "model", "effort", "suggested", "session", "handovers",
          "iterm", "section", "folder", "started", "updated"]
GONE_FIELDS = ("rollup",)  # header fields of older notes that are dropped when a note is saved
# Task types, Git commit style (Conventional Commits, plus improve, enhance and other): the type
# is stored in the note header and prefixes session names. Common ones first.
TYPES = {"feature": "feat", "fix": "fix", "improve": "improve", "enhance": "enhance",
         "refactor": "refactor", "docs": "docs", "test": "test", "perf": "perf", "style": "style",
         "build": "build", "ci": "ci", "chore": "chore", "revert": "revert", "other": "other"}
TYPE_ALIASES = {"feat": "feature", "improvement": "improve", "enhancement": "enhance",
                "performance": "perf", "doc": "docs", "documentation": "docs", "tests": "test"}
TYPE_LIST = "|".join(TYPES)
# Task codes: each job root in a project gets one (A1..A9, B1..B9, ..., Z9, AA1, ...) in start
# order, kept once given ("code:" header). A subtask's code adds its position: A1.2.1.
# Codes are worked out from the root code and the folder position, never stored per subtask,
# so notes from before 1.17.0 (when codes used bars, A1.2.1) show with dots too.
CODE_RE = re.compile(r"^[A-Z]+[1-9]$")
# Subtasks nest at most this deep below a job: 1, 1.1, 1.1.1. Deeper work is done inside that
# chat as to-do items.
MAX_DEPTH = 3
SECTIONS = ["Task", "Gist in", "Work", "Result", "Gist out", "Children's results", "Handoff"]
OPENERS = ("auto", "iterm", "print")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
FORCE_TERMINAL = False  # open-step / start: the band says this chat is drawn in a terminal
NO_OFFER = False  # open-step: the step is already on the band; don't save it twice


def die(msg, code=1):
    print(f"flow: {msg}", file=sys.stderr)
    sys.exit(code)


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:50].strip("-") or "job"


def sq(s):
    return "'" + s.replace("'", "'\\''") + "'"


def expand(p):
    return os.path.realpath(os.path.abspath(os.path.expanduser(p)))


def under(path, folder):
    """True when <path> is <folder> or inside it (both resolved)."""
    path, folder = expand(path), expand(folder).rstrip(os.sep) or os.sep
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def write_atomic(path, text):
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ---------- settings ----------

DEFAULTS = {
    "soft_limit": 150,            # thousands of tokens: a session finishes its current step, then
                                  # hands off (150 = 150K; 10000 or more is read as raw tokens)
    "hard_limit": 200,            # thousands: a session hands off now, mid-step if need be
    "cold_handoff": 100,          # thousands: the meter's Hand off button shows for a chat this
                                  # big whose prompt cache has gone cold (0 = off)
    "router": True,               # suggest a model and effort per note; off: chats start on the
                                  # default model unless one is picked with `flow model`
    "folder_limits": {},         # {"<folder>": thousands}: a different soft limit inside a folder
    "note_root": "git",           # where a chat's notes live: "git" (git root, else the folder),
                                  # "folder" (the chat's folder), or one fixed folder path
    "separation": {"enabled": False, "protected": []},  # protected folders: manual steps only
    "opener": "auto",             # auto | iterm | print
    "iterm_profile": "",          # iTerm2 profile for new tabs ("" = default profile)
    "auto_retire": False,         # no longer used: finished chats are always kept (old configs)
    "trash_days": 7,
    "roots": [],                  # .session-flow-note folders for `tree --json` (globs allowed)
    "project_folders": [],        # parent folders whose direct subfolders are projects
    "modules": {"flow": True, "meter": True},  # the band's parts on or off (also the pane's Settings tab):
                                  # flow = the band's flow steps (manual steps, model pick; off: shown in the chat only);
                                  # meter = the context meter and Hand off button (the one cold-chat offer)
}
CONFIG_HELP = {
    "soft_limit": "thousands of tokens at which a session finishes its current step, then hands off (150 = 150K)",
    "hard_limit": "thousands of tokens at which a session hands off now (200 = 200K; at least the soft limit)",
    "cold_handoff": "thousands: the meter offers Hand off when a chat this big has gone cold (0 = off)",
    "router": "true: each note gets a suggested model and effort, used unless one is picked (flow model)",
    "folder_limits": 'per-folder soft limits in thousands, e.g. {"~/big-repo": 300} (the hard limit keeps its gap)',
    "note_root": '"git" (default), "folder", or a fixed folder for all notes',
    "separation": 'desktop-only folders: the protected list never gets terminal tabs, e.g. {"enabled": true, "protected": ["~/Work/Company"]}',
    "opener": "how new sessions open from a terminal chat: auto (iTerm2 on a Mac that has it, else print), iterm or print",
    "iterm_profile": "iTerm2 profile name for new tabs (empty = default profile)",
    "auto_retire": "no longer used: finished chats are always kept, so they can be resumed",
    "trash_days": "days a retired chat stays in the trash",
    "roots": '.session-flow-note folders shown by tree --json, e.g. ["~/code/*/.session-flow-note"]',
    "project_folders": 'folders whose subfolders are projects, e.g. ["~/Work/Personal"]',
    "modules": 'the band\'s parts on or off, e.g. {"meter": false} (flow: the band\'s flow steps; meter: the context meter and its Hand off button)',
}
_CFG = None


def read_config_file():
    """(dict, error) from config.json. A missing file is no error."""
    try:
        with open(SETTINGS) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}, "config.json is not a JSON object"
        return data, ""
    except FileNotFoundError:
        return {}, ""
    except (OSError, ValueError) as e:
        return {}, f"config.json can't be read: {e}"


# Settings from before 2.0 that are gone: token_limit (now soft_limit and hard_limit, at their
# new defaults), the roll-up chat's model, the external launcher, and the Terminal.app and tmux
# openers. They are taken out of config.json once.
LEGACY_KEYS = ("token_limit", "rollup_model", "rollup_effort", "launcher", "reflect")
# Module switches of the mods cut in 2.0.0 (progress bar, chat details, shape, reflect, replay).
LEGACY_MODULES = ("progress", "inventory", "shape", "reflect", "replay")
LEGACY_OPENERS = ("terminal", "tmux")


def migrate_config(data):
    """Take the settings that are gone out of config.json (once; logged). Returns the data."""
    gone = [k for k in LEGACY_KEYS if k in data]
    if data.get("opener") in LEGACY_OPENERS:
        gone.append("opener")
    mods = data.get("modules")
    cut = [m for m in LEGACY_MODULES if isinstance(mods, dict) and m in mods]
    if not gone and not cut:
        return data
    data = {k: v for k, v in data.items() if k not in gone}
    if cut:
        data["modules"] = {k: v for k, v in mods.items() if k not in cut}
        gone += [f"modules.{m}" for m in cut]
    with contextlib.suppress(OSError):
        with file_lock(SETTINGS + ".lock"):
            write_atomic(SETTINGS, json.dumps(data, indent=2) + "\n")
        log(f"config: removed old settings {', '.join(gone)} (gone from session-flow)")
    return data


def cfg():
    """Settings merged over DEFAULTS. A bad file or bad value falls back to the default."""
    global _CFG
    if _CFG is None:
        data, err = read_config_file()
        if not err:
            data = migrate_config(data)
        out = json.loads(json.dumps(DEFAULTS))
        for k, v in data.items():
            if k not in DEFAULTS:
                out[k] = v
            elif valid(k, v):
                out[k] = dict(DEFAULTS[k], **v) if isinstance(DEFAULTS[k], dict) and k in ("separation", "modules") else v
        _CFG = out
    return _CFG


def valid(key, v):
    d = DEFAULTS.get(key)
    if key == "opener":
        return v in OPENERS
    if key == "separation":
        return (isinstance(v, dict) and isinstance(v.get("enabled", False), bool)
                and isinstance(v.get("protected", []), list))
    if key == "folder_limits":
        return isinstance(v, dict) and all(is_num(x) for x in v.values())
    if key == "modules":
        return isinstance(v, dict) and all(isinstance(x, bool) for x in v.values())
    if key in ("soft_limit", "hard_limit"):
        return is_num(v)
    if key == "cold_handoff":
        return v == 0 or is_num(v)
    if isinstance(d, bool):
        return isinstance(v, bool)
    if isinstance(d, int):
        return isinstance(v, int) and not isinstance(v, bool) and v > 0
    if isinstance(d, list):
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if isinstance(d, str):
        return isinstance(v, str)
    return True


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


RAW_FROM = 10_000  # a limit of this or more is raw tokens (old configs); below it, thousands


def to_tokens(v):
    """A limit as the user typed it -> tokens: 250 -> 250000; 10000 or more stays as is."""
    v = float(v)
    return int(v) if v >= RAW_FROM else int(round(v * 1000))


def k_str(tokens):
    """250000 -> '250K'."""
    k = tokens / 1000
    return f"{k:g}K"


def protected(folder):
    sep = cfg()["separation"]
    if not sep.get("enabled") or not folder:
        return False
    return any(under(folder, p) for p in sep.get("protected", []) if p)


def trash_days():
    return cfg()["trash_days"]


# ---------- locks ----------

_HELD = {}


@contextlib.contextmanager
def file_lock(path):
    """Exclusive lock on <path> across processes: flock on POSIX, a lock folder elsewhere.
    Re-entrant inside one process."""
    path = os.path.abspath(path)
    key = (path, threading.get_ident())
    if _HELD.get(key):
        _HELD[key] += 1
        try:
            yield
        finally:
            _HELD[key] -= 1
        return
    timeout = float(os.environ.get("FLOW_LOCK_TIMEOUT") or 30)
    deadline = time.time() + timeout
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = None
    lockdir = path + ".d"
    if fcntl:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() > deadline:
                    os.close(fd)
                    die(f"another flow command holds {path}; try again", 75)
                time.sleep(0.05)
    else:
        while True:
            try:
                os.mkdir(lockdir)
                break
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(lockdir) > 120:
                        os.rmdir(lockdir)  # left by a crashed run
                        continue
                except OSError:
                    pass
                if time.time() > deadline:
                    die(f"another flow command holds {lockdir}; try again", 75)
                time.sleep(0.05)
    _HELD[key] = 1
    try:
        yield
    finally:
        _HELD.pop(key, None)
        if fd is not None:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
        else:
            with contextlib.suppress(OSError):
                os.rmdir(lockdir)


def notes_lock(path):
    """The lock for every note in one project's .session-flow-note folder."""
    p = os.path.abspath(path)
    d = p if os.path.isdir(p) else os.path.dirname(p)
    while True:
        if os.path.basename(d) in (NOTES_DIR, OLD_NOTES_DIR):
            return file_lock(os.path.join(d, ".flow.lock"))
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    base = os.path.join(p if os.path.isdir(p) else os.path.dirname(p), NOTES_DIR)
    return file_lock(os.path.join(base, ".flow.lock"))


def notes_dir(project):
    """<project>/.session-flow-note, after moving an old session-flow-note/ there."""
    project = os.path.abspath(project)
    new, old = os.path.join(project, NOTES_DIR), os.path.join(project, OLD_NOTES_DIR)
    if os.path.isdir(old) and not os.path.lexists(new):
        try:
            os.rename(old, new)
            log(f"migrate: moved {old} to {new}")
            retarget_gitignore(project)
        except OSError as e:
            log(f"migrate: could not move {old}: {e}")
            return old
    return new


def new_note_path(path):
    """A path inside an old session-flow-note/ folder, moved to its .session-flow-note/ place."""
    parts = os.path.abspath(path).split(os.sep)
    if OLD_NOTES_DIR not in parts:
        return path
    i = len(parts) - 1 - parts[::-1].index(OLD_NOTES_DIR)
    base = notes_dir(os.sep.join(parts[:i]) or os.sep)
    return os.path.join(base, *parts[i + 1:])
