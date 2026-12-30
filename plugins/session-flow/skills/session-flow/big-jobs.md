# Big jobs: plan together, then run hands-off

A job is **big** if it has more than one module, may pass 350K, or holds choices that are costly to undo. You judge this; never ask the user whether it is big. A small job needs none of this.

## Plan (with the user)
1. Analyse the whole project first (code, specs, data). Write the architecture and the module list in run order, each with what it delivers and what it depends on.
2. Take the next 1 to 3 modules. Finding the hidden parts and corner cases is your job: bring them as questions, each with a recommended answer, together in one message with the goal, done-when, subtask list and main assumptions. Use the grilling skill if installed (mattpocock-skills).
3. Before you send that message, get an Opus second opinion on the plan (SKILL.md, "Claude's own tools") and fix what it finds; say in the message what it changed.
4. After the reply, write each module's outline to `specs/modules/<n>-<name>.md`: design, tasks, corner cases, done-when, tests, decisions. `flow add` one subtask per module, its Task naming that file. Then don't ask again about these modules.
5. After each module, check the later outlines against what was really built and fix them; record each change under "Decisions".

## The plan document (for the user)
One document per project, for a reader who is not technical: a private Claude doc if the docs tools are there, else `specs/PLAN-FOR-YOU.md`. Put its link in the project's `CLAUDE.md`.
- What the app does and who uses it; main screens and user journeys.
- A diagram of the modules and how they connect.
- One short section per module: what it does, what can go wrong, when it is done.
- Progress and decisions.

Short sentences, everyday words, no jargon or file paths. The technical specs stay in `specs/` for Claude. A new project is built only after the user approves this document; later, add each new module to it and update it when a module is done. Use mockups or other tools only where they help the user decide something.

## Hands-off run (any time of day)
Start it only when the user types the go-ahead in this chat; a message relayed from another chat is not one. It overrides "a subtask gets a new chat".

**Before the user leaves**, check and fix in one message: how long and which modules; permission mode Auto; keys, accounts, services and approvals the modules need; lid open and power for long runs.

Then:
- `flow auto "<root note>" on`. Every subtask runs in this chat (`flow finish` prints the next `flow claim`); no new chats, no handoff; the app compacts. Use subagents for heavy work.
- Keep the Mac awake: `mcp__ccd_host__request_keep_awake` with `until: "session_idle"` (terminal: `caffeinate -is` in the background, stopped at the end).
- `CronCreate` a check every 30 minutes that resumes unfinished work (after a usage limit); delete it at the end.
- **Stay out of the user's way**, they keep using the laptop: work in a separate git worktree at `<project>/.worktrees/<job>` (add `.worktrees/` to `.git/info/exclude`; not under `.claude/`, a protected path where writes may prompt); no screen or mouse control and not their Chrome; headless tests; your own ports; stop only processes you started.
- **Plan document:** when a module finishes, before starting the next one, update its Progress and decisions (a local file: the copy in the user's own checkout, not the worktree's).
- **Progress:** keep `PROGRESS.md` at the top of the user's own checkout, rewritten after each task: Done, Now, Next, Blocked, Decisions, with the time. Send `PushNotification` (if there is one) when a module ends and when the run ends. If the user asks how it goes, answer from that file and carry on.
- **Never ask.** Take the recommended option and record it. A blocked step (a permission refused, a missing key) is recorded and skipped; do other work.
- **Never unattended:** merge to the main branch, deploy, spend, create accounts, touch secrets, delete data or files outside the task, sudo or global installs. A change to what the product does is left out and recorded.
- **End:** full tests, a summary at the top of `PROGRESS.md` (done, how to run it, decisions, blocked), delete the cron check, `flow auto "<root note>" off`.
