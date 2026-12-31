"""tree --json, hide and unhide: the job tree the panes read."""

# ---------- tree --json ----------

def read_meta(path):
    """Front matter of a note as a dict, or None when it can't be read (never dies)."""
    try:
        with open(path) as f:
            text = f.read(4000)
    except (OSError, UnicodeDecodeError):
        return None
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return None
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def trashed_ids():
    out = set()
    try:
        for day in os.scandir(TRASH):
            if not day.is_dir():
                continue
            for proj in os.scandir(day.path):
                if proj.is_dir():
                    for f in os.scandir(proj.path):
                        if f.name.endswith(".jsonl"):
                            out.add(f.name[:-6])
    except OSError:
        pass
    return out


def tree_node(d, label, trash, parent_type="", root_code=""):
    meta = read_meta(os.path.join(d, "NOTE.md"))
    if meta is None:
        return None
    # A note with no type of its own (made before types, or by hand) takes its parent's.
    ttype = task_type(meta.get("type", "")) or parent_type
    if not label:
        root_code = meta.get("code", "") if CODE_RE.match(meta.get("code", "")) else ""
    code = full_code(root_code, label)
    name = meta.get("job", "") or os.path.basename(d)
    kids = []
    try:
        entries = sorted((int(e.name.split("-", 1)[0]), e.name) for e in os.scandir(d)
                         if e.is_dir() and re.match(r"^\d+-", e.name))
    except OSError:
        entries = []
    if label and len(label.split(".")) >= MAX_DEPTH:
        entries = []  # the pane and the tree draw at most MAX_DEPTH levels below a job
    for num, sub in entries:
        k = tree_node(os.path.join(d, sub), f"{label}.{num}" if label else str(num), trash, ttype, root_code)
        if k:
            kids.append(k)
    status, sid = meta.get("status", ""), meta.get("session", "")
    if status == "done":
        verdict = "finished"
    elif sid and sid in trash:
        verdict = "deleted"
    elif status == "working" and sid and any(os.path.exists(os.path.join(MARKERS, sid + x)) for x in ("", "-hard")):
        verdict = "token-limit"
    elif status == "working":
        verdict = "running"
    elif status == "waiting":
        verdict = "waiting"
    else:
        verdict = "pending"
    sessions = [{"id": h, "iterm": "", "verdict": "handover"}
                for h in (x.strip() for x in meta.get("handovers", "").split(",")) if h and h != sid]
    if sid:
        sessions.append({"id": sid, "iterm": meta.get("iterm", ""), "verdict": verdict})
    # The pane's Start chat: the next subtask of a waiting note, when none is running.
    if any(k["status"] in ("working", "waiting") for k in kids):
        nxt = None
    else:
        nxt = next((k for k in kids if k["status"] != "done"), None)
    if status == "waiting" and nxt and nxt["status"] == "pending" and not nxt["sessions"]:
        nxt["startable"] = True
    return {
        "label": label, "name": name, "code": code, "title": chat_name(ttype, code, name),
        "type": ttype, "started": (meta.get("started", "") or "")[:10],
        "note": os.path.join(d, "NOTE.md"), "folder": meta.get("folder", ""),
        "status": status, "verdict": verdict,
        "model": dict(zip(("model", "effort", "how"), note_pick(meta)),
                      suggested=pick_text(*parse_suggested(meta.get("suggested", ""))[:2]),
                      why=parse_suggested(meta.get("suggested", ""))[2]),
        "waitingOn": sum(1 for k in kids if k["status"] != "done"),
        "sessions": sessions,
        "done": (status == "done") + sum(k["done"] for k in kids),
        "total": 1 + sum(k["total"] for k in kids),
        "children": kids,
        "startable": False,
    }


def cwd_project(cwd):
    """(project folder, label) for the one project a chat's folder belongs to.
    Under a config "project_folders" entry P: P/<name>/... -> P/<name>, labelled
    '<basename P>/<name>'; P itself -> P, labelled '<basename P>'. Anywhere else: the
    note_root folder (by default the git root, else the folder), labelled by its name."""
    cwd = expand(cwd)
    best = None
    for pf in cfg()["project_folders"]:
        base = expand(pf)
        if under(cwd, base) and (best is None or len(base) > len(best)):
            best = base
    if best:
        kind = os.path.basename(best.rstrip(os.sep)) or best
        rel = os.path.relpath(cwd, best)
        parts = [x for x in rel.split(os.sep) if x not in ("", ".")]
        if not parts:
            return best, kind
        return os.path.join(best, parts[0]), f"{kind}/{parts[0]}"
    root = notes_home(cwd)
    return root, os.path.basename(root.rstrip(os.sep)) or root


def build_tree(roots, labels=None):
    import glob
    trash = trashed_ids()
    projects, seen = [], set()
    roots = list(roots)
    for r in list(roots):
        if os.path.basename(r.rstrip("/")) == OLD_NOTES_DIR:  # old setting: also the new name
            roots.append(os.path.join(os.path.dirname(r.rstrip("/")), NOTES_DIR))
    for r in roots:
        for base in sorted(glob.glob(os.path.expanduser(r))):
            base = os.path.abspath(base)
            if os.path.basename(base) == OLD_NOTES_DIR:
                base = notes_dir(os.path.dirname(base))
            if base in seen or not os.path.isdir(base):
                continue
            seen.add(base)
            jobs = []
            try:
                names = sorted(e.name for e in os.scandir(base) if e.is_dir())
            except OSError:
                continue
            hidden = hidden_jobs(base)
            with contextlib.suppress(Exception, SystemExit):
                ensure_codes(base)
            for name in names:
                try:
                    node = tree_node(os.path.join(base, name), "", trash)
                except Exception:
                    node = None
                if node:
                    node["hidden"] = name in hidden
                    jobs.append(node)
            proj = os.path.dirname(base)
            name = (labels or {}).get(proj) or os.path.basename(proj)
            projects.append({"name": name, "path": proj, "jobs": jobs})
    return {"generatedAt": dt.datetime.now().isoformat(timespec="seconds"), "projects": projects}


HIDDEN_FILE = ".hidden"


def hidden_jobs(base):
    """Job folder names hidden from the pane in one .session-flow-note folder."""
    try:
        with open(os.path.join(base, HIDDEN_FILE)) as f:
            v = json.load(f)
        return {x for x in v if isinstance(x, str)} if isinstance(v, list) else set()
    except (OSError, ValueError):
        return set()


def cmd_hide(args, hide=True):
    """hide/unhide <job note>: the pane's Remove section, and showing it again."""
    if not args:
        die(f"usage: {'hide' if hide else 'unhide'} <job note>", 64)
    note = os.path.abspath(expand(args[0]))
    job = os.path.dirname(note) if note.endswith("NOTE.md") else note
    base = os.path.dirname(job)
    if os.path.basename(base) not in (NOTES_DIR, OLD_NOTES_DIR) or not os.path.isfile(os.path.join(job, "NOTE.md")):
        die(f"not a job's root note: {args[0]}", 2)
    name = os.path.basename(job)
    with notes_lock(base):
        cur = hidden_jobs(base)
        new = (cur | {name}) if hide else (cur - {name})
        if new != cur:
            write_atomic(os.path.join(base, HIDDEN_FILE), json.dumps(sorted(new), indent=1) + "\n")
    log(f"{'hide' if hide else 'unhide'} {job}")
    print(f"{'HIDDEN' if hide else 'SHOWN'}: {name} (notes and chats are kept)")


def cmd_tree(args):
    import glob
    args, cwd = list(args), None
    if "--cwd" in args:
        i = args.index("--cwd")
        cwd = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    roots = [a for a in args if not a.startswith("--")]
    if cwd is not None and not cwd:
        print("--cwd needs a folder", file=sys.stderr)
        sys.exit(64)
    if cwd is None and not roots and not cfg()["roots"]:
        cwd = os.getcwd()
    if cwd is not None:
        proj, label = cwd_project(cwd)
        # The chat's own note may live in a project below its folder (see note_bases):
        # then that project is the one to show.
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        mine = find_note_for_session(cwd, sid) if sid else None
        if mine:
            base = os.path.dirname(mine.path)
            while os.path.basename(base) not in (NOTES_DIR, "") and os.path.dirname(base) != base:
                base = os.path.dirname(base)
            owner = os.path.dirname(base)
            if os.path.basename(base) == NOTES_DIR and os.path.abspath(owner) != os.path.abspath(proj):
                proj, label = owner, cwd_project(owner)[1]
        # glob.escape: a folder name with [ or * must not act as a pattern.
        data = build_tree([glob.escape(notes_dir(proj))], {proj: label})
    else:
        data = build_tree(roots or cfg()["roots"])
    print(json.dumps(data, indent=1 if "--pretty" in args else None))
