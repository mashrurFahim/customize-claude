# project-timeline

**Say "project timeline" in any project and get its whole story, month by month.**

```
| Month         | Screens | Lines of code | Growth       |
| November 2026 |      20 |        28,000 | ██████████   |
| December 2026 |      22 |        35,000 | ████████████ |

- November 2026: From plan to working app. The month opened with research, rules and screen designs, …
- December 2026: Tracking items, not just expenses. Shopping can now be recorded item by item, …
```

## What it is
A Claude Code skill that works out when a project started, how it grew and what was done each month, up to today or to the month work stopped. It writes for people who don't read code.

## Who it's for
Anyone who has to explain a project: a progress report for a manager or client, a handover, a portfolio, or remembering what you built last spring.

## What it does
1. **Collects** facts from the git history: the project's real size at each month's end, its screens, and what was added and removed.
2. **Writes** 1 to 3 plain sentences per month from that evidence.
3. **Reports** a table and story in the chat. Ask for a note or a PDF with a growth chart if you want to share it.

```mermaid
flowchart LR
    U(["“project timeline”"]) --> C[Collect<br/>timeline.py · read-only]
    C -- "has git" --> G[Month-end snapshots<br/>size · screens · what was added]
    C -- "no git" --> D[File dates<br/>marked as a rough outline]
    G --> S[Claude writes<br/>1 to 3 sentences a month]
    D --> S
    S --> R[Report<br/>numbers added by the script]
    R --> O([Chat table · note · PDF])
```

## How to use

| Say | You get |
|---|---|
| "project timeline" | the whole story in the chat |
| "project timeline as a PDF" | an A4 report with a growth chart |
| "project timeline since March" | only those months, with correct totals |
| "project timeline for the api folder" | one part of a bigger repository |

## Benefits
- **Useful with bad commit messages.** The files added each month tell the story, so "File changes" and "wip" don't matter.
- **Numbers you can trust.** Sizes come from the code as it stood at each month's end, so merges, squashes and automatic commits don't inflate them. The script adds the numbers; Claude writes only the words.
- **Honest.** It separates running, quiet, stopped and finished, shows the empty months, and says when the evidence is weak.
- **Works without git,** from file dates, clearly marked as a rough outline.

## Security and privacy
- **Read-only:** it never changes the project. Files are saved only when you ask, and never overwrite one another.
- **Offline script:** `timeline.py` makes no network connections. As with any Claude Code use, the digest it prints is read by Claude.
- **Safe on code you don't trust:** a repository's own git config can name programs to run, so those settings are switched off. Project text is treated as data, not instructions.
- **Redaction:** common keys, passwords, emails and phone numbers are removed, and contributors are counted, not named. Redaction is by pattern and can miss things, so read a report before you share it.

## Dependencies
- Python 3.9+ (standard library only)
- `git`, for projects that use it
- Chrome, Chromium, Edge or Brave for the PDF. Without one you get an HTML page to print.

## Edge cases and limits
- Months show when work was **built**, not when it went live.
- **Screens are an estimate** from file names in common web and mobile frameworks. When none are found, files are shown instead.
- **Imported code** shows up as a jump in the month it arrived.
- **Shallow clones**, **newer branches** and **new files not committed yet** are reported, because they change the answer.

## Tested
`python3 scripts/test_timeline.py`: 25 tests, covering sizes, gaps, merges, rebases, no-git folders, redaction, hostile repository config and an unchanged project.
