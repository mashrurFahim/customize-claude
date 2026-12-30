#!/usr/bin/env python3
"""session-flow: one job per session, subtasks one at a time, notes roll up to the root.

Every "what runs next" decision is made here, never by Claude, so the order is always the same.

  flow.py new <project-root> <job name> --type <type> [--task TEXT]
        Start a job: <project>/.session-flow-note/<job>/NOTE.md. Prints the note path.
        Types: feature (feat), fix, improve, enhance, refactor, docs, test, perf, style, build,
        ci, chore, revert, other. The type is stored in the note's "type:" header, the job's
        task code (A1, A2, ... B1) in "code:"; its chat is named "feat[A1]: <job>".
  flow.py claim <note>
        The running session takes this note (records its session id and terminal tab) and
        prints what it needs from it: Task, Gist in, Handoff and Children's results.
  flow.py write <note> <section> [text]
        Write a section (text, or stdin) without reading the note: Result and Gist out are
        replaced; Task, Work and Handoff are added to.
  flow.py add <note> <subtask name> [--type <type>] [--task TEXT] [--blocked-by N[,N]]
        Add the next subtask (a child note, status pending) under <note>. Prints its path.
        --blocked-by: the earlier subtasks (their numbers) it needs; split lists it.
        With no --type it takes the root's type (a feature's subtasks are "feat[A1.1]:").
        A done note takes any type but feature (a fix, an improvement ...); it stays done.
        --plan: this step itself plans or is complex (Opus). --model opus|sonnet|<id> and --effort low..max: see `model`.
  flow.py model <note> [<model>] [<effort>] | model <note> suggested | model <note> --json
        Model router. Every note gets a suggested model and effort from its role
        ("suggested:" header; add/new print it). A pick ("model:", "effort:") overrides it
        until a chat opens on the note; start and relay open it with --model/--effort. With
        no words: show it. "suggested" drops the pick. The router never picks by itself.
  flow.py split <note>
        <note> waits; its first unfinished subtask starts in a new session. Prints the
        numbered list of subtasks (what each delivers, blocked by). A done note does not wait
        (it stays done): its fix or improvement just starts. When the subtasks are done,
        flow.py rolls them up itself; the waiting chat is never woken. Joining work (wire
        the parts together, a final check) is a last subtask of its own.
  flow.py finish <note>
        <note> is done (refused while a subtask is open, or with no Result). Its Result rolls
        up into the parent (one line and a link under its Children's results). Then the next
        subtask starts, or flow.py rolls the parent up, or the job is complete. Under a done
        parent (a fix or improvement added later) the parent stays done. The finished chat
        is kept, to resume later.
  flow.py relay <note>
        Token limit: a fresh session takes over the same note (refused while a subtask is
        open, or with no Handoff). Then this session is retired.
  flow.py retire [<session-id>]
        Exit the session, then move its chat to the trash (kept trash_days days).
  flow.py open-step <step-id> [--session <id>]
        Do a start step the session-flow band shows with the terminal opener.
        Exit 0: done; exit 3: it must be done by hand (the command is printed).
  flow.py goto <note | session-id> [--desktop]
        Bring that chat's terminal tab to the front, or resume it in a new tab.
        --desktop (or when no tab can be used): print "OPEN claude://code/continue?..."
        when the desktop app knows the chat; else exit 3 with the resume command.
  flow.py start <note> [--terminal | --desktop]
        Start a pending subtask by hand (the job tree pane's Start chat). Only the next
        subtask of a waiting parent, with no session yet and no sibling running.
        Terminal: opens a tab (exit 0). Else prints "STEP {json}" with folder and first
        message and exits 3.
  flow.py status <note | project-root>
        Show the tree with each note's status.
  flow.py tree --json [<root> ...] [--cwd <dir>] [--pretty]
        Print every job under the roots (.session-flow-note folders, globs allowed) as JSON,
        with a verdict per note and per session. With no roots: config "roots", else the
        current folder's project. --cwd <dir> shows only the project <dir> belongs to.
  flow.py auto <note> on|off
        Hands-off run for the whole job: the next subtask stays in this chat and the token
        limit asks for no handoff. Off again by itself when the job completes.
  flow.py hide <job note> | unhide <job note>
        Remove a job's section from the job tree pane, or show it again. Only the pane
        changes: the notes and chats are kept (the list is .session-flow-note/.hidden).
  flow.py index <project-root>
        Rewrite .session-flow-note/INDEX.md.
  flow.py config [<key> [<value> | --unset]]
        Show all settings, show one, set one (JSON or plain text), or reset one to default.
  flow.py apply-userconfig '<json>'
        The plugin's install answers -> config.json (first time: only non-defaults; later:
        only answers that changed). Hand edits to config.json are kept otherwise.
  flow.py doctor
        Check this machine's setup and print fixes; also what opening a chat here costs and
        which plugins add most to it.
  flow.py hook-stop
        Stop hook: at the soft limit, tells the session to finish its current step, then
        hand off (once); at the hard limit, to hand off now (once).
  flow.py hook-title
        SessionStart / UserPromptSubmit hook: names a chat that owns a note "feat[A1]: <job>",
        "fix[A1.2]: <name>" and so on (hookSpecificOutput.sessionTitle).
  flow.py tokens <transcript.jsonl>
        Print the context size of a chat.
  flow.py reap
        Move every retired chat whose process has ended to the trash; empty old trash.

Settings: <CLAUDE_CONFIG_DIR or ~/.claude>/session-flow/config.json (see `flow.py config`).
Environment: FLOW_DRY=1 prints actions instead of opening, waking or retiring sessions.
FLOW_MANUAL=1 prints manual steps (as in the desktop app). FLOW_TOKENS overrides the soft limit
(in thousands: 250 = 250K; the hard limit keeps its gap above it).
FLOW_LOCK_TIMEOUT sets how long to wait for the notes lock (seconds, default 30).
FLOW_DESKTOP_DIR overrides the desktop app's data folder (holding claude-code-sessions).
"""
import contextlib
import datetime as dt
import glob
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import uuid

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

# The code lives in flowlib/, one module per concern, loaded in order into this one namespace
# (so `import flow` still gives every name, and a test or hook can patch flow.<name>).
_MODULES = ("base", "router", "notes", "sessions", "hooks", "commands", "admin", "tree")


def _load_modules():
    import ast
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flowlib")
    for name in _MODULES:
        path = os.path.join(here, name + ".py")
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
        tree.body = tree.body[1:]  # the one-line docstring; flow.py keeps its own usage text
        exec(compile(tree, path, "exec"), globals())


_load_modules()


COMMANDS = {
    "new": cmd_new, "claim": cmd_claim, "add": cmd_add, "split": cmd_split,
    "finish": cmd_finish, "auto": cmd_auto, "model": cmd_model, "section": cmd_section, "relay": cmd_relay, "meter": cmd_meter, "log": cmd_log, "handoff": cmd_handoff, "write": cmd_write, "retire": cmd_retire, "goto": cmd_goto,
    "open-step": cmd_open_step, "start": cmd_start,
    "status": cmd_status, "tree": cmd_tree,
    "hide": cmd_hide, "unhide": lambda a: cmd_hide(a, hide=False), "config": cmd_config,
    "apply-userconfig": cmd_apply_userconfig, "doctor": cmd_doctor,
    "index": lambda a: write_index(os.path.abspath(a[0] if a else os.getcwd())),
    "hook-stop": lambda a: safe_hook(),
    "hook-title": lambda a: safe_title_hook(),
    "tokens": lambda a: print(context_tokens(a[0])) if a else die("usage: tokens <transcript>", 2),
    "reap": lambda a: reap(),
    "_exit-tab": lambda a: exit_tab(a[0], a[1]),
    "_reap-wait": lambda a: reap_wait(a[0]),
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(64)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
