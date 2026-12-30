---
name: session-flow
description: Job notes and one-at-a-time sessions for work that spans more than one session. Each job gets a note at <project>/.session-flow-note/<job>/NOTE.md; big jobs split into subtasks, each in its own new session; sessions hand off at the token limit. Use when a new project or module is started, when a big change needs planning or splitting, when a message says "Run the session-flow skill", when a hook reports the token limit, when the user asks to close out or wrap up a chat, or /session-flow. Not for a question, a small edit or a fix that one session can finish.
---

# Session flow

A job is work that spans more than one session, or a new project or module. A question, a small edit or a fix one session can finish needs no note: just do it. Steps run **one at a time, in order**. `flow` means `python3 <this skill's folder>/scripts/flow.py`; it makes every "what next" decision (which session opens, when a parent rolls up, who hands off). Never open or delete sessions any other way.

Rare details (openers, desktop steps, every command, settings, the pane, hooks): read `reference.md` **only when you need one**.

## The note

Header (only flow.py changes it): `job`, `type`, `code`, `status` (pending, working, waiting, done), `blocked_by`, `model`, `effort`, `suggested`, `session`, `handovers`, `iterm`, `section`, `folder`, dates. Sections: **Task** (what to do, and a done-when anyone can check), **Gist in** (flow.py), **Work** (short log), **Result** (required to finish), **Gist out** (what the next step needs), **Children's results** (flow.py: one line and a link per subtask), **Handoff** (token limit only). Handoff and Gist out end with a `Suggested skills:` line (e.g. tdd, code-review); flow.py adds `none named` when missing (at `flow write`, and at `flow finish` for an empty Gist out). The root note is the index of its job: its Children's results list every part.

Write sections with `flow write <note> <section> "<text>"` (or stdin): Result and Gist out are replaced, Work and Handoff added to. Write for an agent that never saw this chat: facts, paths, decisions, why. No secrets.

Types: feature (`feat`), fix, improve, enhance, refactor, docs, test, perf, style, build, ci, chore, revert, other. Chats are named `feat[A1]: <job>`, `fix[A1.2]: <name>` by a hook.

## 1. Start

**"Run the session-flow skill. Your note: <path>":** run `flow claim "<note>"`. It prints the Task, Gist in, any Handoff and Children's results: that is all you need; don't read the note file or old chats. If it prints a `SIDEBAR SECTION:` line, file this chat as it says (desktop app only; skip if it fails). Then do what the message says.

**A `Model: switch this chat to …` line:** the user asked for this switch by sending that line, so handle it as your very first step, alone, before the claim and before anything else (never in the same batch as `flow claim`): (1) `ToolSearch` with `select:mcp__ccd_session_mgmt__get_session,mcp__ccd_session_mgmt__set_session_model,mcp__ccd_session_mgmt__set_session_effort`; (2) `get_session` with `session_id: "self"` to read the current model and effort (a suffix like `[1m]`, or a newer version of the same family, doesn't count as a difference); (3) call only the setter whose value differs from the line (`set_session_model` / `set_session_effort` on `"self"`). Both already match (the user may have picked them in the model menu): call no setter and say nothing about it. If the id is not offered, use the newest one of the same family from the list the result gives. A refused call means the user is keeping their own choice: go on without mentioning it. Only when a call returns an error may you say "Pick <model> in the model menu" (quote the error); never say this chat can't switch without having made the call. Then go on with the claim.

**A new job, no note yet:**
1. Project root = the git root of the folder (else that folder). If it is another project's job, or a different job from this chat's, say so in one line and suggest a new chat in the right folder. Then pick the kind of work from the request and the folder, say it in one line, and ask only if it is truly unclear:

| Kind | Sign | Route |
|---|---|---|
| New project | empty or missing folder, or the user wants to create one | grill with the `grilling` skill (and `domain-modeling` for docs, from mattpocock-skills) if installed, plan with `big-jobs.md`; the user approves the plan document; build module by module |
| New module | a new area in an existing project | read what exists, plan that module (`big-jobs.md`), then build |
| Change to a module | existing behaviour | a short outline in Task, then build (big: `big-jobs.md`) |
| Small fix or question | a few lines, or no file change | just do it, no planning |

How chats, subtasks and runs work stays as this skill says, whatever skill did the asking.
2. Write the goal and a checkable done-when yourself from the ask and the code. A big job is planned first (`big-jobs.md`). Otherwise grill (the grilling skill) only if the user asks, or the goal itself can't be worked out.
3. Pick the type yourself (feature, fix, improvement, enhancement; the rest under "other").
4. Desktop app only (the terminal has no sidebar): file this job's chats in a sidebar section named after the job, without asking. Create it with `mcp__ccd_sidebar__create_section`, add `--section <id>` below, and file this chat with `mcp__ccd_sidebar__move_sessions` (`session_ids ["self"]`). Subtask chats file themselves at claim.
5. `flow new "<project root>" "<job name>" --type <type> --task "<the ask in the user's words, and a done-when anyone can check>"`. It prints the note path.
6. If `INDEX.md` shows open jobs, mention them in one line.

## Big jobs and hands-off runs

A job with more than one module, or that may pass 350K, or with choices costly to undo, is **big**: you judge this. Read `big-jobs.md` before starting it (plan each module with the user first). Read it too when the user wants you to work on your own ("do it yourself", "I'm going to sleep", "check back in 2 hours").

## Decide, don't ask

The user wants a finished outcome, not a back-and-forth. Settle type, naming, design and implementation choices yourself (the recommended option), and list the ones the user might change under "Decisions" in Result. They change the outcome afterwards, in a new session. Ask only for what Rules lists, or when a wrong guess would waste the whole task.

## 2. Work

Do only this note's Task; log key steps and decisions in Work. Use Claude's own skills and the Opus second opinion as "Claude's own tools" below says. When done, a short retro (what to change next time) is optional. Before the first edit, estimate the context this task will need (a new chat already uses about 75K before any work). If it may pass 350K, split it into 2 or 3 subtasks first (section 3), also when this task is itself a subtask, so each finishes under the 400K limit. Otherwise don't split.

### Claude's own tools

Run these yourself with the Skill tool at these moments, without being asked; skip one that isn't in this session's skills list, and don't run one just to tick it off.

| Moment | Use |
|---|---|
| a new project has no `CLAUDE.md` | `/init` |
| a code change is finished, more than a few lines | `/code-review medium`, then fix the real problems. Higher levels only when the user asks |
| a big change, or code that grew messy | `/simplify`, before the review |
| the change touches sign-in, permissions, payments, secrets or personal data | `/security-review` |
| the change can be seen in a running app | `/run`, and look at it |
| hard bug, tests first, new screens | `diagnosing-bugs`, `tdd`, `frontend-design`, if installed |

**Opus second opinion** (it replaces `/advisor`, which Claude Code turns off in January 2027): start one helper agent with `model: opus` that only reads and answers, never edits. Give it the goal, the note path, the files and your plan or diff, and ask what is wrong, missing or simpler. Do it (1) in a planning chat, on a plan before the user sees it; (2) in a Sonnet chat, before committing to an approach that is costly to undo, or when the same problem has beaten you twice. Not for small or clear work. You decide what to take, and log it in Work.

**Show it.** Just before each one, write one line in the chat that starts with its name: "**/code-review** · checking the sign-in change" or "**Opus second opinion** · checking the plan". In Result, add a line `Tools used:` with each and what it found.

## 3. Split into subtasks

For a job too big for one session, something new and big, or a fix, revamp or sub-feature of finished work. Nests at most 3 levels (1, 1.1, 1.1.1); `flow add` refuses deeper: do that as to-do items.
1. A subtask is a compound phase one session can finish; granular steps are its to-dos. Merge 2 or 3 small or tightly linked ones into one.
2. In run order: `flow add "<note>" "<step>" [--type <type>] [--blocked-by <earlier numbers>] --task "<what, inputs with paths, done when>"`. Joining work (wire parts together, a final check) is the last subtask. Models: a job's own chat is Opus, its subtasks are Sonnet, all at medium. Add `--plan` only to a subtask that itself plans, designs or manages something complex (Opus). Otherwise never pick a model yourself: show flow.py's suggestions; if the user names one, `flow model "<note>" <opus|sonnet> [effort]`. Haiku runs no chats: use it (`model: haiku`) only for a helper agent that gathers context, like reading old notes, handoffs or earlier chats, never for code, planning or decisions.
3. Write in Work why you split. `flow split "<note>"` prints the numbered list (what each delivers, blocked by): check the sizes yourself (fix with `flow add` first), show the list and go on without asking.
4. **Stop.** One line: "Waiting for subtasks: <names>." A later follow-up here becomes a new subtask.

A fix inside a subtask's own Task is done there. A fix or improvement to finished work is `flow add --type fix|improve|…` on the deepest note that owns that part (INDEX.md or `flow status <project>`), then `flow split` on it. A done note stays done.

## 4. Finish

When the Task's done-when holds:
1. Check the claims are true now (files exist, tests pass). Write "not confirmed" for anything you couldn't check.
2. `flow write` Result and Gist out.
3. `flow finish "<note>"`. It refuses while a subtask is open or Result is empty; it rolls up and starts the next subtask in a new chat (whatever this chat's size), or reports the job complete. This chat is kept.
4. Reply in at most 4 lines: what was done, the note path, what flow.py printed (next session, any MANUAL STEP word for word, the KEPT line).

## 5. Token limit (a hook tells you)

At the soft limit (400K) finish the step you are on, start no new one, then hand off; at the hard limit (450K) hand off at once. Never hand off a task that is nearly done (only a few small steps left): finish it in this chat. A note with open subtasks is not nagged.
1. `flow write "<note>" Handoff "<where it stands, what is done, the exact next step, files, open questions; Suggested skills: …>"`.
2. `flow relay "<note>"`. A fresh session takes over; this one is retired. Reply in one line.

A chat with no note: `flow new`, fill Task, Work and Handoff, then relay. The context meter's Hand off button does the same for a cold big chat.

## 6. One-off close-out

The user asks to close out or wrap up a chat that has no job note and whose work is complete (a one-off): don't create a job. Write a short farewell note to `<project root>/.session-flow-note/one-offs/YYYY-MM-DD-<short-topic>.md` with: what it was for (1 or 2 sentences), what was done (one line per piece: what, where, how), and where things are (paths). No secrets. Reply in at most 3 lines with its path. If work remains, it is not a one-off: `flow new`, fill Task, Work and Handoff, then `flow relay`.

## Rules

- One session works at a time; never parallel unless the user asks.
- A parent never finishes while a subtask is open.
- Never delete, archive or retire a session any other way.
- Show any MANUAL STEP to the user word for word as the last lines of your reply.
- Ask before deleting data, secrets or accounts, paid services, merging to main, deploying.
