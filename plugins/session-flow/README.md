# session-flow

A Claude Code plugin that keeps a job on one clear track: a note per job, one session at a time, a handoff before a chat gets too big.

- A **job** is work that spans more than one session, or a new project or module. Each gets a note: `<project>/.session-flow-note/<job>/NOTE.md`. A question, a small edit or a one-session fix needs no note.
- A job too big for one session splits into **subtasks**: compound phases, each in its own new chat, one after another, never in parallel. Granular steps are the subtask's to-dos.
- A parent waits. When its subtasks are done, `flow.py` rolls their results up into its note by itself (no model call), so the root note is the index of the whole job.
- At 400K tokens a chat finishes its step and hands off to a fresh chat on the same note; at 450K it hands off at once. A nearly finished task is completed instead.
- Every job has a type (feature, fix, improvement, …) and a task code (A1, A2, …). Chats are named `feat[A1]: <job>`, `feat[A1.1]: <subtask>`.
- Each note gets a **suggested model and effort** (Opus plans and manages, Sonnet does the planned work, both at medium; Haiku only helps gather context). You can pick another; it never switches by itself.
- It uses Claude's own skills at the right moment (`/code-review`, `/simplify`, `/security-review`, `/run`, `/init`) and an **Opus second opinion** on plans and hard choices, and says so in the chat each time.
- Finished chats are kept; only you remove them.

Works in the terminal (`claude` CLI) and the Claude desktop app.

## Quick start

```
/plugin marketplace add mashrurFahim/customize-claude
/plugin install session-flow@customize-claude
```

Answer the install questions (all have defaults), start a new chat, then say what you want:

> Start a new job: add a dark mode to the settings page. Use session-flow.

Claude asks the type, writes the note with a checkable done-when, and works. If a part would not fit in one chat it adds subtasks, **shows the numbered list (what each delivers, blocked by) and asks whether the size is right**, then the first opens in a new chat. Each subtask writes its Result and finishes; the next starts. Read the root note's Result for the whole job. Other things to say: "add a fix for …", "wrap up", "close out this chat" (a one-off gets a short farewell note), or `/session-flow`.

Check the setup with `python3 ~/.claude/plugins/cache/customize-claude/session-flow/*/skills/session-flow/scripts/flow.py doctor` (or ask Claude: "run flow doctor").

Needs Claude Code 2.1.287+ and Python 3.8+. Nothing else.

### By hand (skill only)

No band and no pane; notes, subtasks and handoffs all work. Install only one of the two ways (both makes the Stop hook run twice; `flow doctor` warns).

```bash
git clone https://github.com/mashrurFahim/customize-claude
cp -R customize-claude/plugins/session-flow/skills/session-flow ~/.claude/skills/
```

Then add the Stop and title hooks to `~/.claude/settings.json` (merge into any `hooks` you have):

```json
{
  "hooks": {
    "Stop": [{ "hooks": [{ "type": "command",
      "command": "python3 \"$HOME/.claude/skills/session-flow/scripts/flow.py\" hook-stop", "timeout": 10 }] }],
    "SessionStart": [{ "hooks": [{ "type": "command",
      "command": "python3 \"$HOME/.claude/skills/session-flow/scripts/flow.py\" hook-title", "timeout": 10 }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command",
      "command": "python3 \"$HOME/.claude/skills/session-flow/scripts/flow.py\" hook-title", "timeout": 10 }] }]
  }
}
```

### What's in a note

| Section | Written by |
|---|---|
| Task | whoever created it: what to do, and when it is done |
| Gist in | flow.py: what the step before left |
| Work | this chat: a short log |
| Result | this chat, before finishing |
| Gist out | this chat: what the next step needs (ends with `Suggested skills:`) |
| Children's results | flow.py: one line and a link per subtask |
| Handoff | this chat, only at the token limit |

`flow.py` enforces the rules: a parent never finishes while a subtask is open, no finish without a Result, one subtask at a time.

## Terminal and desktop app

New chats open in a new iTerm2 tab (macOS) or, with the `print` opener (also on Linux/WSL), flow.py prints the exact `cd … && claude …` command. The **Opener** setting picks `auto` (iTerm2 if installed, else print), `iterm` or `print`.

The desktop app can't be driven from a script, so flow.py prints a **MANUAL STEP**; the band above the prompt turns it into a button (**Start next session** opens a new chat with its first message filled in). Without the plugin, do the printed step yourself.

## The band and the pane

**Band** (above the prompt): the flow step (next session, model pick) and the **context meter**, e.g. `142K / 150K · cache warm 38m`. **Hand off** shows at the limit, or for a big chat whose prompt cache went cold; it writes a Handoff into the note with no model call, then relays.

**Pane** (`/flow`; `/flow task`, `/flow jobs`, `/flow settings` open a tab):

- **Task**: the job this chat belongs to, with this chat's to-do list under its row and its subtasks nested (this chat marked `◂ you`). A chat outside any job sees the whole tree.
- **All jobs**: every job of the project, subtasks nested, each with a status. Press a row for **Go to chat**, **Start chat** (the next subtask only), **Open note**, and **Model** (Opus, Sonnet, Effort, Suggested).
- **Settings**: On/Off for Flow steps and Context meter, soft limit ◀ ▶, router, opener.

## Settings

One file: `~/.claude/session-flow/config.json` (or `$CLAUDE_CONFIG_DIR/session-flow/`). Show all with `flow.py config`, set with `flow.py config <key> <value>`, reset with `--unset`. Install questions (`/config` in Claude Code) write only answers that differ from the default or changed.

| Key | Default | Meaning |
|---|---|---|
| `soft_limit` | `400` | thousands of tokens: finish the current step, then hand off |
| `hard_limit` | `450` | thousands: hand off at once, even mid-step |
| `cold_handoff` | `0` | thousands: a chat this big whose cache went cold gets the Hand off button (`0` = off) |
| `router` | `true` | suggest a model and effort per note |
| `folder_limits` | `{}` | per-folder soft limit, e.g. `{"~/big-repo": 300}` |
| `note_root` | `"git"` | where notes live: `git`, `folder`, or one fixed folder |
| `separation` | off | desktop-only folders: listed folders never get terminal tabs, only manual steps |
| `opener` | `"auto"` | `auto`, `iterm` or `print` |
| `iterm_profile` | `""` | iTerm2 profile for new tabs (use one that doesn't start `claude`) |
| `trash_days` | `7` | days a retired chat stays in the trash |
| `roots`, `project_folders` | `[]` | where the pane looks for jobs |
| `modules` | `{"flow": true, "meter": true}` | the band's two parts |

An old `config.json` loses `token_limit`, `rollup_*`, `launcher`, `terminal`/`tmux` openers and the cut mods' switches once (logged).

## Trash, doctor, troubleshooting

A finished chat is kept. A chat that handed off (`flow relay`) or that you asked to delete (`flow retire`) moves to `~/.claude/session-flow/trash/<date>/` for `trash_days` days; move its `.jsonl` back to `~/.claude/projects/<folder>/` to restore it. Actions are logged in `session-flow/flow.log`.

`flow.py doctor` checks Python, settings, the Stop hook, benAI mods session-flow covers, the opener, gitignored notes and the desktop app, with a fix for each problem.

| Problem | Fix |
|---|---|
| A long chat never hands off | `flow doctor`: the Stop hook is missing |
| Hands off twice, or two bands | plugin and a hand-made Stop hook both installed; remove one |
| No new tab opens; a command is printed | `print` opener, Linux/WSL, or a desktop-only folder: run it, or set `opener` |
| macOS "not allowed to send Apple events" | System Settings → Privacy & Security → Automation: allow your terminal to control iTerm2 |
| New iTerm2 tab starts its own `claude` | set `iterm_profile` to a plain profile |
| "a subtask is already running" | one at a time; finish it, or open it with Go to chat |
| "no Result" when finishing | write the Result section, then finish again |

Testing without opening chats: `FLOW_DRY=1` prints what would happen; `FLOW_MANUAL=1` acts as in the desktop app.

## More

- [SKILL.md](skills/session-flow/SKILL.md): the rules Claude follows. [reference.md](skills/session-flow/reference.md): every command and detail, read only when needed.
- `tests/test_flow.sh`: tests (no chats opened). Layout: `hooks/` (band, pane, modules, core), `src/` (`flow.py` and `flowlib/`, the code to edit).
- `skills/session-flow/scripts/flow.py` is built: edit `src/`, then run `python3 src/build.py`. The tests fail when it is out of date.
- [CHANGELOG.md](CHANGELOG.md). Older design notes: [docs/history/](docs/history/all-in-one-design.md).

License: MIT.
