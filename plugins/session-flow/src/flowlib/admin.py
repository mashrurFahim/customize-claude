"""Status, config, userconfig and doctor commands."""

def cmd_status(args):
    p = os.path.abspath(args[0] if args else os.getcwd())
    if os.path.isfile(p) or os.path.isfile(os.path.join(p, "NOTE.md")):
        tree(Note(p).root())
        return
    base = notes_dir(p)
    if not os.path.isdir(base):
        print("no session-flow jobs here")
        return
    for d in sorted(os.listdir(base)):
        q = os.path.join(base, d, "NOTE.md")
        if os.path.isfile(q):
            tree(Note(q))


def cmd_config(args):
    data, err = read_config_file()
    if not err:
        data = migrate_config(data)
    if err:
        print(f"flow: {err}; using defaults", file=sys.stderr)
    if not args:
        c = cfg()
        for k in DEFAULTS:
            mark = "" if k in data else "  (default)"
            print(f"{k} = {json.dumps(c[k])}{mark}")
            print(f"    {CONFIG_HELP[k]}")
        for k in data:
            if k not in DEFAULTS:
                print(f"{k} = {json.dumps(data[k])}  (unknown key)")
        print(f"\nfile: {SETTINGS}")
        print(f"opener now: {opener()}   mode now: {mode(os.getcwd())}")
        return
    key = args[0]
    top, _, sub = key.partition(".")
    if top not in DEFAULTS:
        die(f"unknown setting {top!r}; known: {', '.join(DEFAULTS)}", 2)
    if len(args) == 1:
        v = cfg()[top]
        print(json.dumps(v[sub] if sub and isinstance(v, dict) else v))
        return
    if err:
        die(f"fix or remove {SETTINGS} first", 1)
    if args[1] == "--unset":
        if sub:
            data.setdefault(top, {}).pop(sub, None)
        else:
            data.pop(top, None)
    else:
        raw = args[1]
        try:
            val = json.loads(raw)
        except ValueError:
            val = raw
        if sub:
            cur = dict(cfg()[top]) if isinstance(cfg()[top], dict) else {}
            cur[sub] = val
            val = cur
        if isinstance(DEFAULTS[top], str) and not isinstance(val, str):
            val = raw
        if not valid(top, val):
            die(f"bad value for {top}: {json.dumps(val)} ({CONFIG_HELP[top]})", 2)
        data[top] = val
    os.makedirs(STATE, exist_ok=True)
    with file_lock(SETTINGS + ".lock"):
        write_atomic(SETTINGS, json.dumps(data, indent=2) + "\n")
    global _CFG
    _CFG = None
    print(f"{top} = {json.dumps(cfg()[top])}")


# The plugin's install questions (userConfig) -> config.json keys.
USERCONFIG = {
    "separation": "separation.enabled",
    "protected_folders": "separation.protected",
    "opener": "opener",
    "auto_retire": "auto_retire",
    "trash_days": "trash_days",
    "soft_limit": "soft_limit",
    "hard_limit": "hard_limit",
    "cold_handoff": "cold_handoff",
    "router": "router",
}
APPLIED = os.path.join(STATE, "userconfig-applied.json")


def userconfig_values(raw):
    """Plugin option values -> {config key: value}, skipping fields that are absent or bad."""
    out = {}
    for field, key in USERCONFIG.items():
        if field not in raw:
            continue
        v = raw[field]
        if field == "protected_folders":
            items = v if isinstance(v, list) else re.split(r"[,;\n]", str(v or ""))
            v = [x.strip() for x in items if isinstance(x, str) and x.strip()]
        elif field in ("trash_days", "soft_limit", "hard_limit", "cold_handoff") and isinstance(v, float) and v.is_integer():
            v = int(v)
        out[key] = v
    return out


def default_of(key):
    top, _, sub = key.partition(".")
    d = DEFAULTS[top]
    return d.get(sub) if sub else d


def cmd_apply_userconfig(args):
    """Write the plugin's install answers into config.json, without undoing hand edits:
    the first time only answers that differ from the defaults are written; after that only
    answers that changed since the last time. Prints each key it set."""
    if not args:
        die("usage: apply-userconfig '<json of the plugin options>'", 2)
    try:
        raw = json.loads(args[0])
        if not isinstance(raw, dict):
            raise ValueError
    except ValueError:
        die("apply-userconfig: give a JSON object", 2)
    want = userconfig_values(raw)
    os.makedirs(STATE, exist_ok=True)
    with file_lock(SETTINGS + ".lock"):
        try:
            with open(APPLIED) as f:
                last = json.load(f)
            if not isinstance(last, dict):
                last = None
        except (OSError, ValueError):
            last = None
        data, err = read_config_file()
        if err:
            die(f"fix or remove {SETTINGS} first", 1)
        changed = []
        for key, v in want.items():
            if (v == default_of(key)) if last is None else (key in last and last[key] == v):
                continue
            top, _, sub = key.partition(".")
            if sub:
                cur = data.get(top) if isinstance(data.get(top), dict) else dict(DEFAULTS[top])
                val = dict(cur, **{sub: v})
            else:
                val = v
            if not valid(top, val):
                print(f"flow: skipped {key}: bad value {json.dumps(v)}", file=sys.stderr)
                continue
            data[top] = val
            changed.append(key)
        if changed:
            write_atomic(SETTINGS, json.dumps(data, indent=2) + "\n")
        write_atomic(APPLIED, json.dumps(want, indent=1) + "\n")
    global _CFG
    _CFG = None
    for key in changed:
        print(f"SET {key} = {json.dumps(want[key])}")


def stop_hooks():
    """Every Stop hook command that runs flow.py hook-stop, from settings and installed plugins."""
    found = []
    for name in ("settings.json", "settings.local.json"):
        try:
            with open(os.path.join(CONFIG, name)) as f:
                s = json.load(f)
        except Exception:
            continue
        for group in (s.get("hooks") or {}).get("Stop") or []:
            for h in group.get("hooks") or []:
                if "hook-stop" in str(h.get("command", "")):
                    found.append(f"{name}: {h.get('command')}")
    try:
        with open(os.path.join(CONFIG, "plugins", "installed_plugins.json")) as f:
            plugins = json.load(f).get("plugins") or {}
        for key, entries in plugins.items():
            if key.split("@")[0] != "session-flow":
                continue
            for e in entries if isinstance(entries, list) else [entries]:
                path = (e or {}).get("installPath", "")
                hj = os.path.join(path, "hooks", "hooks.json")
                if os.path.isfile(hj) and "hook-stop" in open(hj).read():
                    found.append(f"plugin {key}")
    except Exception:
        pass
    return found


def first_context(transcript):
    """Context size of a chat's first model request: the fixed cost of opening a chat."""
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"usage"' not in line:
                    continue
                with contextlib.suppress(ValueError):
                    d = json.loads(line)
                    u = (d.get("message") or {}).get("usage")
                    if u and not d.get("isSidechain"):
                        return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                                + u.get("cache_creation_input_tokens", 0))
    except OSError:
        pass
    return 0


def listing_chars(path):
    """Characters of a skill's, agent's or command's name and description: what every chat
    carries in its skill and agent lists."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read(6000)
    except OSError:
        return 0
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return 0
    d = re.search(r"^description:(.*?)(?=^[A-Za-z_-]+:|\Z)", m.group(1), re.S | re.M)
    return len(os.path.basename(os.path.dirname(path))) + (len(d.group(1).strip()) if d else 0)


def plugin_weights():
    """[(estimated tokens, plugin, summary)] for every enabled plugin, biggest first."""
    import glob
    enabled = {}
    for name in ("settings.json", "settings.local.json"):
        with contextlib.suppress(Exception):
            with open(os.path.join(CONFIG, name)) as f:
                enabled.update(json.load(f).get("enabledPlugins") or {})
    with contextlib.suppress(Exception):
        with open(os.path.join(os.getcwd(), ".claude", "settings.json")) as f:
            enabled.update(json.load(f).get("enabledPlugins") or {})
    try:
        with open(os.path.join(CONFIG, "plugins", "installed_plugins.json")) as f:
            installed = json.load(f).get("plugins") or {}
    except Exception:
        installed = {}
    out = []
    for key, on in enabled.items():
        if not on or key not in installed:
            continue
        e = installed[key]
        path = ((e[0] if isinstance(e, list) and e else e) or {}).get("installPath", "")
        if not os.path.isdir(path):
            continue
        manifest = {}
        with contextlib.suppress(Exception):
            with open(os.path.join(path, ".claude-plugin", "plugin.json")) as f:
                manifest = json.load(f)

        def files(field, default, pattern):
            dirs = manifest.get(field) or [default]
            dirs = [dirs] if isinstance(dirs, str) else dirs
            found = set()
            for d in dirs:
                if not isinstance(d, str):
                    continue
                full = os.path.join(path, d)
                found.update([full] if os.path.isfile(full) else glob.glob(os.path.join(full, pattern)))
            return sorted(found)
        skills = files("skills", "skills", os.path.join("*", "SKILL.md"))
        agents = files("agents", "agents", "*.md")
        cmds = files("commands", "commands", "*.md")
        chars = sum(listing_chars(x) for x in skills + agents + cmds)
        mcp = os.path.isfile(os.path.join(path, ".mcp.json")) or bool(manifest.get("mcpServers"))
        bits = [f"{len(skills)} skills"] if skills else []
        bits += [f"{len(agents)} agents"] if agents else []
        bits += [f"{len(cmds)} commands"] if cmds else []
        bits += ["MCP servers (their tools add more)"] if mcp else []
        out.append((chars // 4, key.split("@")[0], ", ".join(bits) or "hooks only"))
    return sorted(out, reverse=True)


def context_report(cwd):
    """What opening a chat here costs, and which plugins add the most to it."""
    import glob
    key = os.path.abspath(cwd).replace("/", "-").replace(".", "-")
    chats = sorted(glob.glob(os.path.join(CONFIG, "projects", key, "*.jsonl")), key=os.path.getmtime)
    first = 0
    for t in reversed(chats[-5:]):
        first = first_context(t)
        if first:
            break
    if first:
        print(f"info  opening context of a chat here: {first // 1000}K (paid again by every new "
              "chat, and re-read on every request)")
    weights = plugin_weights()
    for est, name, what in [w for w in weights if w[0] >= 100][:6]:
        print(f"info    plugin {name}: ~{est / 1000:.1f}K of skill/agent lists; {what}")
    if first > 30_000 and weights:
        print("info  to open chats cheaper, turn off plugins this project does not use: /plugin, "
              'or "enabledPlugins": {"<name>@<marketplace>": false} in <project>/.claude/settings.json')


# The benAI mods whose features session-flow still has (design doc 3d). With both on, two
# context meters, two handoff offers or two settings views show.
BENAI_MARKET = "benai-mods"
BENAI_PORTED = {"handoff": "context meter and Hand off", "cache-clock": "context meter",
                "mods": "Settings tab"}


def benai_installed():
    """benAI mods that are installed and not turned off: [name, ...], from Claude Code's
    plugins/installed_plugins.json and the enabledPlugins in settings.json."""
    names = set()
    with contextlib.suppress(OSError, ValueError, AttributeError):
        with open(os.path.join(CONFIG, "plugins", "installed_plugins.json")) as f:
            names |= {k for k in (json.load(f).get("plugins") or {})}
    enabled = {}
    with contextlib.suppress(OSError, ValueError, AttributeError):
        with open(os.path.join(CONFIG, "settings.json")) as f:
            enabled = json.load(f).get("enabledPlugins") or {}
    names |= {k for k, v in enabled.items() if v}
    out = []
    for key in sorted(names):
        name, _, market = key.partition("@")
        if market == BENAI_MARKET and enabled.get(key) is not False:
            out.append(name)
    return out


def cmd_doctor(args):
    problems = 0
    warns = 0

    def ok(msg, fix=""):
        print(f"ok    {msg}")

    def warn(msg, fix=""):
        nonlocal warns
        warns += 1
        print(f"warn  {msg}" + (f"\n      fix: {fix}" if fix else ""))

    def fail(msg, fix=""):
        nonlocal problems
        problems += 1
        print(f"FAIL  {msg}" + (f"\n      fix: {fix}" if fix else ""))

    v = sys.version_info
    (ok if v >= (3, 8) else fail)(f"python {v.major}.{v.minor}", "install Python 3.8 or newer")
    data, err = read_config_file()
    if err:
        fail(err, f"fix the JSON in {SETTINGS} or delete it to use the defaults")
    else:
        bad = [k for k, val in data.items() if k in DEFAULTS and not valid(k, val)]
        unknown = [k for k in data if k not in DEFAULTS]
        if bad:
            fail(f"bad values (defaults used instead): {', '.join(bad)}",
                 f"python3 {sq(SELF)} config <key> --unset   (see `config` for each key)")
        if unknown:
            warn(f"unknown settings ignored: {', '.join(unknown)}")
        if not bad:
            ok(f"settings: {SETTINGS if data else 'defaults (no config.json yet)'}")
    soft, hard = limits()
    folders = {f: k_str(to_tokens(n)) for f, n in (cfg().get("folder_limits") or {}).items()}
    extra = "".join(f", {f}: {k}" for f, k in folders.items())
    src = " (FLOW_TOKENS)" if os.environ.get("FLOW_TOKENS") else ""
    (ok if soft >= 20_000 else warn)(
        f"limits: soft {k_str(soft)}{src}, hard {k_str(hard)}{extra}",
        f"a limit this small hands off almost at once; set it in thousands: python3 {sq(SELF)} config soft_limit 150")
    if to_tokens(cfg()["hard_limit"]) < to_tokens(cfg()["soft_limit"]):
        warn("hard_limit is below soft_limit, so the hard limit is the soft one",
             f"python3 {sq(SELF)} config hard_limit 200")
    try:
        os.makedirs(STATE, exist_ok=True)
        probe = os.path.join(STATE, f".probe-{os.getpid()}")
        open(probe, "w").close()
        os.remove(probe)
        ok(f"state folder writable: {STATE}")
    except OSError as e:
        fail(f"state folder not writable: {e}", f"check permissions on {STATE}")
    hooks = stop_hooks()
    if not hooks:
        warn("no Stop hook runs flow.py hook-stop, so long chats won't hand off by themselves",
             "install the session-flow plugin, or add to the \"hooks\" in "
             f"{os.path.join(CONFIG, 'settings.json')}:\n"
             f'      "Stop": [{{"hooks": [{{"type": "command", "command": "python3 \\"{SELF}\\" hook-stop", "timeout": 10}}]}}]')
    elif len(hooks) > 1:
        warn("the Stop hook is installed more than once: " + "; ".join(hooks),
             "keep one (the plugin's, or one settings.json entry)")
    else:
        ok(f"Stop hook: {hooks[0]}")
    benai = benai_installed()
    overlap = [n for n in benai if n in BENAI_PORTED]
    if overlap:
        warn("benAI mods still installed, which session-flow now covers (two bars, offers or panes "
             "would show): " + ", ".join(f"{n} ({BENAI_PORTED[n]})" for n in overlap),
             "uninstall them with /plugin, or: " + "; ".join(f"claude plugin uninstall {n}@{BENAI_MARKET}" for n in overlap))
    elif benai:
        ok(f"benAI mods: only {', '.join(benai)} (not covered by session-flow)")
    o = opener()
    if o == "iterm":
        if not IS_MAC:
            fail("opener iterm needs macOS", f"python3 {sq(SELF)} config opener auto")
        elif not iterm_installed():
            warn("opener iterm, but iTerm2 is not in /Applications", f"python3 {sq(SELF)} config opener auto")
        else:
            ok("opener: iTerm2" + (f" (profile {cfg()['iterm_profile']})" if cfg()["iterm_profile"] else ""))
    else:
        ok("opener: print (new sessions are shown as a step to do by hand)")
    sep = cfg()["separation"]
    if sep.get("enabled"):
        missing = [p for p in sep.get("protected", []) if not os.path.isdir(os.path.expanduser(p))]
        if missing:
            warn(f"desktop-only folders not found: {', '.join(missing)}")
        ok(f"desktop-only folders on: {len(sep.get('protected', []))} folder(s) get manual steps only, never terminal tabs")
    else:
        ok("desktop-only folders off")
    for name, val in (("roots", cfg()["roots"]), ("project_folders", cfg()["project_folders"])):
        import glob
        gone = [r for r in val if not glob.glob(os.path.expanduser(r))]
        if gone:
            warn(f"{name} entries match nothing: {', '.join(gone)}")
    cwd = os.getcwd()
    top = git_root(cwd)
    if top:
        home = notes_home(cwd)
        notes_dir(home)
        r = subprocess.run(["git", "-C", home, "check-ignore", "-q", "--no-index", NOTES_DIR + "/"],
                           capture_output=True)
        if r.returncode == 0:
            ok(f"notes are gitignored in {top}")
        elif os.path.isdir(os.path.join(home, NOTES_DIR)):
            warn(f"{NOTES_DIR}/ in {home} is not gitignored", f"add '{NOTES_DIR}/' to {top}/.gitignore")
        else:
            ok(f"no notes yet in {top} (flow new gitignores them)")
    if IS_MAC:
        app = any(os.path.isdir(p) for p in ("/Applications/Claude.app",
                                             os.path.join(HOME, "Applications", "Claude.app")))
        print(f"info  Claude desktop app {'found' if app else 'not found'}"
              + (": there, flow.py shows manual steps and the band turns them into buttons" if app else ""))
    print(f"info  this chat: entrypoint {os.environ.get('CLAUDE_CODE_ENTRYPOINT') or 'none'}, "
          f"mode {mode(cwd)}, tab {current_tab() or 'unknown'}")
    with contextlib.suppress(Exception):
        context_report(cwd)
    if IS_WIN:
        warn("native Windows is untested: new sessions are printed as manual steps")
    print(f"\n{problems} problem(s), {warns} warning(s)")
    sys.exit(1 if problems else 0)
