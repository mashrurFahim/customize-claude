# Changelog

Details and decisions up to 1.19: [docs/history/all-in-one-design.md](docs/history/all-in-one-design.md) (the measurement scripts were removed in 2.0.0).

## 2.3.1 (2027-01-01): one built flow.py

- `flow.py` no longer loads its modules with `exec()` on every run, which skill scanners (NVIDIA SkillSpector) flag as critical. The code to edit is now in `src/`; `python3 src/build.py` joins it into the one `flow.py` that ships. No change in behaviour.
- The tests moved out of the skill folder to `tests/test_flow.sh`, with a new check that `flow.py` matches `src/`.

## 2.3.0 (2026-12-30): Opus plans, Sonnet works; Claude's own tools

- Router simplified: the note's role decides, not keywords, type or size. A job's own chat is suggested Opus, every subtask Sonnet, and a subtask added with the new `--plan` flag (it plans or is complex) Opus. Always medium effort. `--size` is gone.
- Haiku runs no chats any more: it is out of the suggestions, `flow model` and the buttons. It is only for helper agents that gather context. Older notes that suggest Haiku read as Sonnet.
- Terminal chats no longer force every subagent onto Haiku (`CLAUDE_CODE_SUBAGENT_MODEL`), which also hit subagents that write code.
- Desktop: a chat already on a newer version of the suggested family is not switched back.
- The `/advisor` hookup is gone (Claude Code turns the advisor off on January 5, 2027), with its manual step. Instead an Opus helper agent gives a second opinion on plans and on costly choices, in the terminal and the desktop app.
- Claude's own skills are used at set moments (`/code-review`, `/simplify`, `/security-review`, `/run`, `/init`), named in the chat and listed in Result under `Tools used:`.

## 2.2.1 (2026-12-30): coding build steps go to Sonnet

- Router: a `build` step whose Task is really coding (it asks to build, implement or create a module, page, feature, API …) is suggested Sonnet · medium instead of Haiku, and is never guessed size S for being short. Build tooling (deps, bundler, packaging) stays on Haiku.

## 2.2.0 (2026-12-28): narrower trigger, closeout folded in

- The skill now triggers only for work that spans more than one session (a new project or module, a big change, a token-limit handoff, a close-out), not for every small edit.
- One-off close-out (from the retired `session-closeout` skill): a chat with no job note and nothing left to do gets a short farewell note in `.session-flow-note/one-offs/`.
- New projects and big jobs grill with Matt Pocock's `grilling` skill (mattpocock-skills) when installed, instead of `project-prep`, which was removed from this repo along with `objective-sessions`.

## 2.1.0 (2026-12-24): plan-first big jobs, hands-off runs, 5.6 models

- Opus and Sonnet are now 5.6 in suggestions, the pane and the desktop model line (`claude-opus-5-6`, `claude-sonnet-5-6`); Haiku stays 5.5.
- A new job is routed by kind (new project, new module, change, small fix); new projects plan with `project-prep`, and the user approves a plain-language plan document before building.
- Big jobs are planned module by module first (`big-jobs.md`); `flow auto <note> on` then runs the job hands-off in one chat, with progress in `PROGRESS.md`.
- A hands-off run updates the plan document after each module and keeps its worktree in `.worktrees/`.
- Limits: `soft_limit` 400K and `hard_limit` 450K (were 150K / 200K); the cold-chat Hand off button is off by default (`cold_handoff` 0).
- A nearly finished task is completed in its chat, not handed off.
- A task that may pass 350K is split before the first edit.
- A new chat switches model or effort only when it differs from the current one.
- Claude decides type, sidebar section, split sizes and design choices itself and lists them in Result; it asks only before risky actions.

## 2.0.2 (2026-12-12): note-writing fixes
- `flow write` no longer adds a second `Suggested skills:` line when the text already ends with one run on at the end of its last line; that line is moved to a line of its own.
- A subtask's header now has its code (`code: A1.2`), written at `flow add`; older subtask notes get it on their next save.
- `flow finish` gives an empty Gist out a `Suggested skills: none named` line (fill, not refuse: an empty Gist out is allowed). Rolled-up parents get it too.

## 2.0.1 (2026-12-11): Work-app fixes
- Model switch: the `Model: switch this chat to ...` step now runs first, alone, and a chat may only say it can't switch after the call itself errors (a Work chat loaded the tools, never called them, and said it couldn't).
- Task tab to-do: also mirrors the desktop app's `update_plan` tool (items, advance, done, start); before, it showed "No to-do list yet" next to a full list in the chat.
- `/handoff` belonged to another plugin and was refused, which stopped the context meter from starting. The meter now starts anyway, and `/flow-handoff` is always ours.
- Includes the sidebar sections below.
- Sidebar sections (desktop app): `flow new --section <id>`, `flow section`, a `section:` header field on the job root; subtask chats file themselves at `flow claim` with `move_sessions`. Flat sections, no nesting.

## 2.0.0 (2026-12-08): the lighter redesign
Engine
- Cut the roll-up chat (`flow split --rollup` is refused; joining work is the last subtask) and the desktop "nest this chat" step. Parent wake is gone (auto roll-up never needed it).
- Cut the prompt hook's cold-chat block; the meter's Hand off button is the one cold path.
- Openers: only `iterm` and `print` (`auto` = iTerm2 on a Mac that has it, else print). Terminal.app, tmux and `launcher` are gone.
- Limits: `soft_limit` 150K (finish the step, then hand off) and `hard_limit` 200K (hand off at once) replace `token_limit` (400K). An old `config.json` is migrated once.
- Router: three roles. Opus plans, Sonnet builds code with an Opus advisor (`--advisor opus` in a terminal chat), Haiku does size S, docs, style, chore, ci, build and subagents.
- A Task with no done-when gets a prompt to write one; `flow add --blocked-by`; `flow split` prints the numbered list (what each delivers, blocked by); Handoff and Gist out carry `Suggested skills:`; Children's results is one line and a link per subtask.
- `flow.py` (3,039 lines) is split into `scripts/flowlib/` (base, router, notes, sessions, hooks, commands, admin, tree); `flow.py` is the entry point.
Docs
- SKILL.md rewritten lean (description about 400 characters; only jobs that edit files or need more than one session; grill big asks, subtask = compound phase, merge small ones, confirm the list, soft/hard limits, optional retro, implement then tdd then code-review). reference.md and both READMEs trimmed to match, with a quick start.
- Removed `docs/measure/` and `scripts/measure_tokens.py`; the old design doc moved to `docs/history/`.
Mods and pane
- Cut mods: the progress bar (and its `plan` tool), the chat details in the Task tab (helpers, connectors, files, skills, cost), Shape, Reflect and Replay, with their tests, commands (`/shape`, `/reflect`, `/replay`), band slots, Settings rows and the Replay tab. `NOTICE` (Replay's Apache-2.0 credit) goes with Replay.
- Meter: Keep warm (`/keepwarm`) is gone. Its **Hand off** button is the one cold-cache handoff path.
- Settings tab: only the switches left: Flow steps, Context meter, soft limit, router, opener (auto → iterm → print). `modules` is now `{"flow": true, "meter": true}`; an old `config.json` loses the cut switches and the `reflect` key once (logged).
- Pane: three tabs (Task, All jobs, Settings). The job tree is the main view: Task shows this chat's job tree with its to-do list (now `hooks/pane/todo.tsx`, fed by `TodoWrite`/`TaskCreate`/`TaskUpdate`); a chat outside any job sees the whole tree there.
- `flow doctor` warns only about benAI mods session-flow still covers (handoff, cache-clock, mods).

## 1.19.0 (2026-12-06)
- Desktop app: the suggested (or picked) model is applied. The new chat's first message carries `Model: switch this chat to Sonnet 5.5 · low first (model claude-sonnet-5-5, effort low).`, and SKILL.md step 1 has the chat switch itself with the app's `set_session_model` / `set_session_effort` on `"self"` before it claims the note (the app may ask to approve). The desktop new-chat link has no model parameter (checked in the app), so this is the only way.
- Two desktop apps side by side (e.g. Claude and a "Claude Work" copy): Start and Go to chat open in the app the button was pressed in. Both apps claim `claude://`, so on macOS the link goes to the running app by its bundle id (`open -b $__CFBundleIdentifier`), not to the default one. `flow goto` also finds chats of a second app's data folder (`Application Support/Claude-*`).
- The subtasks bar of a waiting parent chat updates by itself (every 15 s while it has open subtasks); before, it stayed at the counts it had when the chat went quiet ("Tasks 0/6").
- A chat whose folder is above its project (a desktop environment folder like `~/Work/Company`, with the notes in `~/Work/Company/app`) finds its own note: `tree`, the pane's Task tab, the band and the hooks look in the project folders right below the chat's folder too. Before, such a subtask chat said "This chat is not part of a session-flow job".

## 1.18.0 (2026-12-05)
- Pane looks less cramped. The tab bar draws the active tab as a filled pill, the others 2 columns apart, Hide as a small ✕, and a thin rule under the bar.
- Task tab: the job sits in a rounded header card (name, status, chat name, progress). Its subtasks get a blank connector row between them and show the short task code and name (`A1.2  Write docs`); this chat's own row is bold, with its to-do list set in under it.
- Chat details: a blank row under its header and between its folding sections.

## 1.17.0 (2026-12-05)
- Task codes use dots, not bars: `feat[A1.2.1]` instead of `feat[A1|2|1]`, in chat names, notes, flow.py output, the band and the pane. Codes are worked out from the note folders, so older notes show with dots too.
- Subtasks nest at most 3 levels below a job (1, 1.1, 1.1.1): `flow add` on a third-level note refuses (do that work in its chat as to-do items), and `flow tree` / the pane draw no deeper.
- Split less: SKILL.md now says to split only when a part would not fit in one session within the token limit, never into granular steps, and not when unsure.

## 1.16.0 (2026-12-05)
- Pane: a new **Task** tab, shown first, with only the job this chat belongs to (a subtask chat shows the job it is under): the job's name and status, its subtasks, and this chat's to-do list right under this chat's row, foldable, done steps struck through and the current one bold.
- The **This chat** tab is gone: its to-do list moved into Task, and its other sections (helpers, connectors, files, skills, cost) sit below the job as **Chat details**, folded until pressed. `/flow chat` opens Task.
- The old Jobs tab is now **All jobs** (`/flow jobs`), unchanged. The `modules.inventory` switch is labelled Chat details.

## 1.15.0 (2026-12-04)
- Model router judges size by the work, not the Task's length: a long Task is a well specified one. `Design: <path>` and "the design doc" no longer make a step a design job; 4+ numbered parts or hard-work words make it L.
- A specified building Task of size M (files named, "done when") is suggested Sonnet · medium.
- Token measurement: B1 replayed under 1.15 rules costs 54.5% less than 1.4.0 counting the root from B1's own start (45.6% counting the root's earlier, unrelated jobs too); see the design doc, section 15.

## 1.14.0 (2026-12-04)
- One colour palette (`hooks/core/palette.ts`) for the band, pane, picker and the desktop progress bar (the bar's purple and Replay's terminal colours now match the rest).
- The pane's tab bar fits a narrow pane: tighter spacing, then short labels (Jobs, Chat, Replay, Set).
- Standalone check: installed alone in a clean setup it brings only its own folder; `flow doctor` is clean and a dry job runs end to end without any benAI mod.
- Token measurement: B1's transcripts replayed under 1.14 rules cost 21.0% less than 1.4.0 (24.6% counting the root from B1's own start); the 50% goal is not met yet (see the design doc, section 14).
- New `docs/measure/model_b1_under_1_13.py` (adds the model router to the 1.5 model).

## 1.13.0
- Settings tab in the pane (module switches, token limit, model router, opener); `modules.flow` and `modules.inventory` switches; `flow doctor` warns about benAI mods session-flow covers.

## 1.12.0
- Reflect offer (off by default): a correction becomes a rule saved to CLAUDE.md or a folder, drafted on Haiku.

## 1.11.0
- Replay tab and band offer: the last turn's file edits, one diff at a time (ported from replay-theater, Apache-2.0, see NOTICE).

## 1.10.0
- Pane tabs: Jobs and This chat (to-do, helpers, connectors, context files, skills, cost).

## 1.9.0
- Shape offer (off by default): a long prompt becomes a 4-part brief on Haiku.

## 1.8.0
- Context meter with cache timer, Hand off button, `/handoff`, manual `/keepwarm`.

## 1.7.0
- Module layout (`hooks/core`, `band`, `modules`) and the progress bar with the deferred `plan` tool (no nudges).

## 1.6.0
- Model router: a suggested model and effort per job and subtask; pick another in the band or pane.

## 1.5.0
- Token cuts: parents roll up without waking, 150K limit, cold-chat handoff, lean SKILL.md plus reference.md, `flow claim` and `flow write`.

## 1.4.0
- Task codes in chat names and the full Git type set.
