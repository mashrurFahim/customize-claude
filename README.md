# Claude Code skills: idea → plan → build → handoff

Four [Claude Code](https://code.claude.com/docs) customizations that work alone or together: one runs every multi-session job as an ordered chain of sessions with one note per job, one builds good-looking interfaces, one tells any project's story month by month, and one gives a straight verdict on AI reels. For interviewing, specs and tickets, use [Matt Pocock's skills](https://github.com/mattpocock/skills) (`mattpocock-skills` in the official plugin directory); session-flow uses its `grilling` skill when it is installed.

| Skill | What it does | Use it when you say… |
|---|---|---|
| [ui-pipeline](skills/ui-pipeline/README.md) | Builds or redesigns an app's interface in one ordered, low-token run, from brief to design system to browser-checked pages | "build me an app", "redesign this UI" |
| [session-flow](plugins/session-flow/skills/session-flow/README.md) | Runs every multi-session job in one fixed order: a note per job, one session at a time, a parent waits for its subtasks, a handoff at the token limit, finished chats retired, and every result rolled up into one note per job. A plugin, for the terminal and the desktop app | "start a new job", "split this up", "close out this chat" |
| [project-timeline](plugins/project-timeline/skills/project-timeline/README.md) | Tells any project's story month by month, from its first day to today or to its end: size, screens and plain sentences, in the chat, as a note or as a PDF. Read-only and offline | "project timeline", "project timeline as a PDF" |
| [reel-verdict](skills/reel-verdict/README.md) | Reads Facebook, Instagram, TikTok and YouTube links or a screen recording about AI, checks the claims and your own setup, and gives a verdict on each. Keeps a log, topics and money ideas in plain files. macOS | "check these reels", "my money ideas" |

## Folder layout

Everything here is one of three kinds of Claude customization, and each custom thing gets its own folder:

```
customize-claude/
├── .claude-plugin/marketplace.json   the marketplace: lists the plugins
├── skills/        one folder per standalone skill (SKILL.md, scripts, README.md, diagram.mmd)
├── plugins/       one folder per plugin; hooks, mods (bands, panes), commands and subagents live inside it
└── connectors/    one folder per custom connector (MCP server)
```

A hook, mod, slash command or subagent is never a top-level folder: it ships inside the plugin it belongs to. `skills/session-flow` and `skills/project-timeline` are links to the skills inside their plugins, so they can still be copied by hand.

## How they fit together

```mermaid
flowchart LR
    U([You: an idea or objective]) -. "optional: grill first" .-> G[grilling<br/>mattpocock-skills]
    G --> SF
    U --> SF[session-flow<br/>one job, steps in order]
    U -- "UI work" --> UI[ui-pipeline<br/>design and build screens]
    SF --> R[Code, docs and results]
    UI --> R
    R --> NT[session-flow notes<br/>roll up to one note per job]
    R -- "look back" --> PT[project-timeline<br/>month-by-month story]
    V([Reels about AI]) --> RV[reel-verdict<br/>check, verdict, log]
    RV -. "a Yay worth building" .-> U
```

## Plugins

[session-flow](plugins/session-flow/README.md) is a plugin: the skill plus its Stop hook, a band of buttons above the prompt for steps it can't do by itself, and the Session flow pane (`/flow`: this project's jobs, and what this chat used). Install it with:

```
/plugin marketplace add mashrurFahim/customize-claude
/plugin install session-flow@customize-claude
```

[project-timeline](plugins/project-timeline/skills/project-timeline/README.md) is a plugin with one skill, so it installs in one step:

```
/plugin install project-timeline@customize-claude
```

The older `session-flow-buttons` mod was folded into this plugin and removed from the marketplace. If you still have it, run `/plugin uninstall session-flow-buttons@customize-claude`.

## Install

1. Copy the skills you want into your personal skills folder (available in every project):
   ```bash
   cp -RL skills/ui-pipeline ~/.claude/skills/
   ```
   Or copy them into one project's `.claude/skills/` folder, to use them only there.
   For session-flow, install the plugin (see [Plugins](#plugins)); to copy it by hand, follow [its README](plugins/session-flow/README.md#by-hand-skill-only).
2. Start a new Claude Code session. Skills load when a session starts.
3. Optional: add a **Skill setup** section to your `~/.claude/CLAUDE.md` (see below).

Skills are invoked automatically when your request matches their description, or by name, e.g. `/ui-pipeline`.

## Configuration (optional)

The skills work with no configuration. (session-flow has its own settings, in `~/.claude/session-flow/config.json`; see [its README](plugins/session-flow/README.md#settings).) To tell them about your folders, add this to `~/.claude/CLAUDE.md` and edit the values:

```markdown
## Skill setup
- Playwright Python: `~/.claude/venvs/playwright/bin/python`
- Design systems folder: `~/.claude/design-systems`
```

| Setting | Used by | Default |
|---|---|---|
| Playwright Python | ui-pipeline | `~/.claude/venvs/playwright/bin/python` |
| Design systems folder | ui-pipeline | `~/.claude/design-systems` |

## Requirements

- Claude Code with skills and plugins.
- `git` for code projects.
- **ui-pipeline** also needs these skills or plugins installed: `ui-ux-pro-max`, `frontend-design`, `impeccable`, `baseline-ui`, `web-design-guidelines` and `webapp-testing`, plus Python with Playwright and Chromium:
  ```bash
  python3 -m venv ~/.claude/venvs/playwright
  ~/.claude/venvs/playwright/bin/pip install playwright
  ~/.claude/venvs/playwright/bin/playwright install chromium
  ```
  A missing stage skill is skipped and reported, not fatal.
- **project-timeline** needs `python3` (3.9+), and Chrome, Chromium, Edge or Brave for PDFs.
- **reel-verdict** needs macOS 26 or later with Apple's command line tools, `python3` (3.9+), and `brew install yt-dlp ffmpeg`.
- **session-flow** needs `python3` (3.8+). New chats open in iTerm2 or as printed commands; in the desktop app, the band's buttons do the steps. macOS fully; Linux and WSL with printed commands; native Windows untested. See [its README](plugins/session-flow/README.md).

## Docs

- [ui-pipeline](skills/ui-pipeline/README.md)
- [session-flow](plugins/session-flow/skills/session-flow/README.md) and its [plugin README](plugins/session-flow/README.md)
- [project-timeline](plugins/project-timeline/skills/project-timeline/README.md)
- [reel-verdict](skills/reel-verdict/README.md)

Each skill's Mermaid diagram source sits in its folder as `diagram.mmd`; the overview is [overview.mmd](overview.mmd). GitHub renders them inline.

## Status

| Skill | Tested |
|---|---|
| ui-pipeline | In use; not re-tested after the setup paths were made generic |
| session-flow | `test_flow.sh`: 345 checks (order rules, refusals, gist, roll-up, relay and stale handoffs, token hook, settings, both openers, the lock, doctor incl. the benAI mods warning). `claude plugin test`: 44 checks of the band (flow step, context meter) and the pane's tabs (Task, All jobs, Settings). `claude plugin validate`: passes. Fresh-user install (empty config, plugin from the marketplace, `flow doctor`, a full job with FLOW_DRY and with the print opener, a subtask relayed twice) passed. Live runs in iTerm2 and Terminal.app passed. tmux: covered by `test_flow.sh` only (not installed here). Desktop app: tested by hand |
| project-timeline | `test_timeline.py`: 25 tests, on Python 3.9 and 3.14. Tried on 8 real projects (web, Android, WordPress, no git). One fresh-session run from the words "project timeline" passed. PDF tested on macOS with Chrome; Windows and Linux untested |
| reel-verdict | `test_reels.py`: 24 offline tests, on Python 3.14 and 3.15. Real links: 3 Facebook reels, 1 TikTok in Bangla, 2 YouTube videos, 1 Short. Instagram and a real phone recording not tested yet |

## License

[MIT](LICENSE)
