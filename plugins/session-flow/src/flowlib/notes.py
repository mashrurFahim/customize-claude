"""Note files: the Note class, task codes, note discovery, INDEX.md and the job tree."""

# ---------- notes ----------

class Note:
    def __init__(self, path):
        path = os.path.abspath(path)
        if not os.path.exists(path):
            path = new_note_path(path)
        if os.path.isdir(path):
            path = os.path.join(path, "NOTE.md")
        if not os.path.isfile(path):
            die(f"no note at {path}", 2)
        self.path = path
        self.dir = os.path.dirname(path)
        with open(path) as f:
            text = f.read()
        m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", text, re.S)
        if not m:
            die(f"{path} has no front matter", 2)
        self.meta = {}
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                self.meta[k.strip()] = v.strip()
        self.body = m.group(2)

    def __getitem__(self, k):
        return self.meta.get(k, "")

    def set(self, **kw):
        self.meta.update({k: str(v) for k, v in kw.items()})
        self.meta["updated"] = now()

    def save(self):
        if not self.meta.get("code"):
            # Keep a code another Note object gave this root since it was read.
            disk = read_meta(self.path) or {}
            if disk.get("code"):
                self.meta["code"] = disk["code"]
        if self.label():
            # A subtask's code follows from its root and its place (A1.2); it is written to the
            # header too, so a reader of the note sees it. Only a root's code is ever read back.
            self.meta["code"] = self.code()
        keys = FIELDS + [k for k in self.meta if k not in FIELDS and k not in GONE_FIELDS]
        head = "\n".join(f"{k}: {self.meta.get(k, '')}" for k in keys)
        write_atomic(self.path, f"---\n{head}\n---\n{self.body}")

    def section(self, name):
        m = re.search(rf"^## {re.escape(name)}\n(.*?)(?=^## |\Z)", self.body, re.S | re.M)
        if not m:
            return ""
        text = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
        return text.strip()

    def append(self, name, text):
        pat = rf"(^## {re.escape(name)}\n)(.*?)(?=^## |\Z)"
        m = re.search(pat, self.body, re.S | re.M)
        if not m:
            self.body = self.body.rstrip() + f"\n\n## {name}\n{text.strip()}\n"
            return
        old = m.group(2).rstrip()
        new = (old + "\n\n" if old else "") + text.strip() + "\n\n"
        self.body = self.body[: m.start(2)] + new + self.body[m.end(2):]

    def replace(self, name, text):
        pat = rf"(^## {re.escape(name)}\n)(.*?)(?=^## |\Z)"
        m = re.search(pat, self.body, re.S | re.M)
        if not m:
            self.append(name, text)
            return
        self.body = self.body[: m.start(2)] + text.strip() + "\n\n" + self.body[m.end(2):]

    @property
    def name(self):
        return self["job"]

    def parent(self):
        p = os.path.join(os.path.dirname(self.dir), "NOTE.md")
        return Note(p) if os.path.isfile(p) else None

    def children(self):
        out = []
        for d in os.listdir(self.dir):
            if re.match(r"^\d+-", d) and os.path.isfile(os.path.join(self.dir, d, "NOTE.md")):
                out.append((int(d.split("-", 1)[0]), Note(os.path.join(self.dir, d))))
        return [n for _, n in sorted(out, key=lambda t: t[0])]

    def open_children(self):
        return [c for c in self.children() if c["status"] != "done"]

    def root(self):
        n = self
        while n.parent():
            n = n.parent()
        return n

    def label(self):
        """1.2.1-style position, '' for the root."""
        parts, n = [], self
        while n.parent():
            parts.append(os.path.basename(n.dir).split("-", 1)[0])
            n = n.parent()
        return ".".join(reversed(parts))

    def project(self):
        return os.path.dirname(os.path.dirname(self.root().dir))

    def where(self):
        return self["folder"] or self.project()

    def title(self):
        return f"{self.code() or self.label() or 'root'} {self.name}"

    def ttype(self):
        """Its own type, else its parent's (a note made before types, or by hand)."""
        n = self
        while n is not None:
            t = task_type(n["type"])
            if t:
                return t
            n = n.parent()
        return ""

    def code(self):
        """Its task code: 'A1' for a job's root, 'A1.2.1' for subtask 2.1. A root with no code
        yet (made before codes) gets one now, with the other roots of its project."""
        r = self.root()
        rc = r["code"]
        if not CODE_RE.match(rc):
            with contextlib.suppress(Exception, SystemExit):
                ensure_codes(os.path.dirname(r.dir))
                rc = (read_meta(r.path) or {}).get("code", "")
            if not CODE_RE.match(rc or ""):
                rc = ""
            if r is self:
                self.meta["code"] = rc
        return full_code(rc, self.label())

    def session_name(self):
        """The chat's display name: 'feat[A1]: <job>', 'fix[A1.2]: <name>' and so on
        ('[A1] <job>' for an older note with no type)."""
        return chat_name(self.ttype(), self.code(), self.name)


def task_type(value):
    """A --type value -> one of TYPES (aliases allowed), or '' when it is not one of them."""
    v = (value or "").strip().lower()
    v = TYPE_ALIASES.get(v, v)
    return v if v in TYPES else ""


def code_for(i):
    """0 -> A1, 8 -> A9, 9 -> B1, ..., 233 -> Z9, 234 -> AA1."""
    letters, n = "", i // 9
    while True:
        letters = chr(65 + n % 26) + letters
        n = n // 26 - 1
        if n < 0:
            break
    return f"{letters}{i % 9 + 1}"


def code_index(code):
    """The inverse of code_for, or -1 for a bad code."""
    if not CODE_RE.match(code or ""):
        return -1
    n = 0
    for ch in code[:-1]:
        n = n * 26 + (ord(ch) - 64)
    return (n - 1) * 9 + int(code[-1]) - 1


def full_code(root_code, label):
    """'A1' + '2.1' -> 'A1.2.1' ('' when the root has no code)."""
    if not root_code:
        return ""
    return f"{root_code}.{label}" if label else root_code


def chat_name(ttype, code, name):
    """'feat[A1.2]: <name>'; with no type '[A1.2] <name>'; with neither just the name."""
    pre, tag = TYPES.get(ttype, ""), f"[{code}]" if code else ""
    return f"{pre}{tag}: {name}" if pre else f"{tag} {name}".strip()


def ensure_codes(base):
    """Give every job root in one .session-flow-note folder a code. A code is kept once given;
    roots with none (new, or made before codes) get the next codes, in start order."""
    if not os.path.isdir(base):
        return
    with notes_lock(base):
        used, missing = [], []
        for e in os.scandir(base):
            p = os.path.join(e.path, "NOTE.md")
            if not e.is_dir() or not os.path.isfile(p):
                continue
            meta = read_meta(p)
            if meta is None:
                continue
            i = code_index(meta.get("code", ""))
            if i >= 0:
                used.append(i)
            else:
                missing.append((meta.get("started", ""), e.name, p))
        nxt = max(used) + 1 if used else 0
        for _, _, p in sorted(missing):
            with contextlib.suppress(Exception, SystemExit):
                n = Note(p)
                n.meta["code"] = code_for(nxt)
                n.save()
                nxt += 1


# A Task with no "done when" gets this line: a vague end invites stopping early, so the Task asks
# for a check anyone can run. `flow write <note> Task "Done when: ..."` replaces it.
DONE_ASK = "Done when: ? (write one check anyone can run: a test passes, a file exists, a command prints X)"


def task_text(task):
    """The Task as written, with the done-when line asked for when it has none."""
    task = task.strip()
    if DONE_WHEN.search(task):
        return task
    return (task + "\n" if task else "") + DONE_ASK


def new_note_text(job, folder, task="", status="pending", ttype="", model="", effort="", suggested="",
                  blocked_by="", section=""):
    meta = {"job": job, "type": ttype, "code": "", "status": status, "blocked_by": blocked_by,
            "model": model, "effort": effort, "suggested": suggested, "session": "", "handovers": "",
            "iterm": "", "section": section, "folder": folder, "started": now(), "updated": now()}
    head = "\n".join(f"{k}: {meta[k]}" for k in FIELDS)
    # No hint comments: every chat that reads a note pays for them (the skill explains the sections).
    body = f"# {job}\n\n" + "".join(f"## {s}\n{task_text(task) if s == 'Task' else ''}\n\n" for s in SECTIONS)
    body = re.sub(r"\n{3,}", "\n\n", body)
    return f"---\n{head}\n---\n{body}"


def git_root(cwd):
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return os.path.normpath(r.stdout.strip())
    except Exception:
        pass
    return ""


def project_root(cwd):
    return git_root(cwd) or cwd


def notes_home(folder):
    """The folder whose .session-flow-note/ holds the notes for work in <folder> (note_root)."""
    nr = cfg()["note_root"] or "git"
    if nr == "git":
        return project_root(folder)
    if nr == "folder":
        return os.path.abspath(folder)
    return expand(nr)


def note_bases(cwd):
    """Every .session-flow-note folder a chat in <cwd> may own a note in, nearest first."""
    out = []
    cands = [notes_home(cwd), cwd_project(cwd)[0]]
    d = expand(cwd)
    while True:
        cands.append(d)
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    for c in cands:
        b = notes_dir(c)
        if os.path.isdir(b) and b not in out:
            out.append(b)
    # A chat whose folder is a parent of its project (a desktop environment folder such as
    # ~/Work/Company with the project in ~/Work/Company/app): the folders right below it.
    with contextlib.suppress(OSError):
        for e in sorted(os.scandir(expand(cwd)), key=lambda e: e.name):
            if e.name.startswith(".") or not e.is_dir():
                continue
            b = os.path.join(e.path, NOTES_DIR)
            if os.path.isdir(b) and b not in out:
                out.append(b)
    return out


def find_note_for_session(cwd, sid):
    if not sid:
        return None
    for base in note_bases(cwd):
        for d, _, files in os.walk(base):
            if "NOTE.md" not in files:
                continue
            p = os.path.join(d, "NOTE.md")
            try:
                with open(p) as f:
                    head = f.read(800)
            except (OSError, UnicodeDecodeError):
                continue
            if re.search(rf"^session: {re.escape(sid)}\s*$", head, re.M):
                return Note(p)
    return None


def retarget_gitignore(project):
    """After a move: a .gitignore line 'session-flow-note/' becomes '.session-flow-note/'."""
    try:
        top = git_root(project)
        if not top:
            return
        gi = os.path.join(top, ".gitignore")
        if not os.path.exists(gi):
            return
        rel = os.path.relpath(os.path.realpath(project), os.path.realpath(top)).replace(os.sep, "/")
        pre = "" if rel == "." else rel + "/"
        olds = {pre + OLD_NOTES_DIR + "/", "/" + pre + OLD_NOTES_DIR + "/"}
        lines = open(gi).read().split("\n")
        news = {s.replace(OLD_NOTES_DIR + "/", NOTES_DIR + "/") for s in olds}
        have_new = any(line.strip() in news for line in lines)
        out, changed = [], False
        for line in lines:
            if line.strip() in olds:
                changed = True
                if have_new:
                    continue
                line = line.replace(OLD_NOTES_DIR + "/", NOTES_DIR + "/")
                have_new = True
            out.append(line)
        lines = out
        if changed:
            write_atomic(gi, "\n".join(lines))
            log(f"gitignore: renamed the notes line in {gi}")
    except Exception:
        pass


def ensure_gitignored(project):
    """Notes are local to this machine: add .session-flow-note/ to the repo's .gitignore.
    Only inside a git work tree; does nothing when a rule (any .gitignore, global
    excludes or .git/info/exclude) already ignores the folder."""
    try:
        top = git_root(project)
        if not top:
            return
        retarget_gitignore(project)
        r = subprocess.run(["git", "-C", project, "check-ignore", "-q", "--no-index",
                            NOTES_DIR + "/"], capture_output=True, timeout=5)
        if r.returncode == 0:
            return
        gi = os.path.join(top, ".gitignore")
        text = open(gi).read() if os.path.exists(gi) else ""
        rel = os.path.relpath(os.path.realpath(os.path.join(project, NOTES_DIR)),
                              os.path.realpath(top)).replace(os.sep, "/")
        line = rel + "/"
        with open(gi, "a") as f:
            if text and not text.endswith("\n"):
                f.write("\n")
            f.write(("\n" if text else "") + "# session-flow notes are local to this machine\n" + line + "\n")
        log(f"gitignore: added {line} to {gi}")
    except Exception:
        pass


# ---------- index ----------

def write_index(project):
    base = notes_dir(project)
    if not os.path.isdir(base):
        return
    open_jobs, done_jobs = [], []
    with contextlib.suppress(Exception, SystemExit):
        ensure_codes(base)
    for d in sorted(os.listdir(base)):
        p = os.path.join(base, d, "NOTE.md")
        if not os.path.isfile(p):
            continue
        n = Note(p)
        working = [x for x in walk(n) if x["status"] in ("working", "waiting")]
        where = working[-1] if working else n
        code = n.code()
        line = f"- **{code + ' ' if code else ''}{n.name}** ({n['started'][:10]}): [{d}/NOTE.md]({d}/NOTE.md)"
        if n["status"] == "done":
            done_jobs.append(line + f", done {n['updated'][:10]}")
        else:
            pos = where.label() or "root"
            open_jobs.append(line + f", now at {pos} {where.name} ({where['status']})")
    title = os.path.basename(os.path.abspath(project)) or project
    text = (f"# Session flow: {title}\n\nOne line per job. Open a job's NOTE.md for everything about it.\n\n"
            "## Open\n" + ("\n".join(open_jobs) or "Nothing open.") +
            "\n\n## Done\n" + ("\n".join(done_jobs) or "Nothing yet.") + "\n")
    write_atomic(os.path.join(base, "INDEX.md"), text)


def walk(n):
    yield n
    for c in n.children():
        yield from walk(c)


def tree(n, depth=0):
    mark = {"done": "x", "working": ">", "waiting": "~", "pending": " "}.get(n["status"], "?")
    print(f"{'  ' * depth}[{mark}] {n.session_name()} ({n['status']})")
    for c in n.children():
        tree(c, depth + 1)
