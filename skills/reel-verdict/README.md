# reel-verdict

**Paste reels about Claude and AI, get a straight answer on each, and never lose one again.**

## What it is
A Claude Code skill. You give it links from Facebook, Instagram, TikTok or YouTube, or a screen recording. It reads what is said and shown, checks it against official sources and your own setup, and gives a verdict.

## Who it's for
Anyone who saves a lot of AI reels and can't tell which are true, useful, or already covered.

## What it does
1. **Logs** every link first, so a failed download is not lost.
2. **Reads** the site's captions, or the speech itself when there are none, plus the text on the screen.
3. **Looks up** the topic in what it already knows. A known topic gets a quick answer.
4. **Checks** new or old claims against official docs, then against your skills, rules and plugins.
5. **Gives a verdict:** Yay (with a plan), Nay (with the reason), Already have it, or Maybe later.

It changes your setup only after you say yes.

```mermaid
flowchart LR
    U([Reel links or<br/>a screen recording]) --> L[1 Log<br/>before reading]
    L --> R[2 Read<br/>captions · speech · screen]
    R -- "site blocks it" --> A[Ask for a<br/>screen recording]
    A --> R
    R --> K{3 Known topic?}
    K -- "yes, fresh" --> V
    K -- "no, or over 30 days old" --> C[4 Check<br/>official sources, then your setup]
    C --> V([5 Verdict<br/>Yay · Nay · Already have it · Maybe later])
    V --> T[(log · topics · money ideas)]
    V -- "Yay, and you agree" --> S[Change your setup]
```

## What it keeps
Plain files, in a folder you choose:

| File | Holds |
|---|---|
| `log.md` | every reel: date, title, topic, verdict, link |
| `topics/` | one file per topic: merged key points, sources, last-checked date |
| `money-ideas.md` | ideas that could earn: effort, evidence versus hype, first step |
| `text/` | what was said and shown in each reel |

Downloaded videos are deleted after reading. Your own recordings are never touched.

## How to use
Paste links and say "check these reels", or `/reel-verdict`. Later: "what reels did I save", "recheck old topics", "my money ideas".

The first time, it asks where to keep the files. The choice is saved in `~/.claude/reel-verdict/config.json`.

## Dependencies
- macOS 26 or later, with Apple's command line tools (`xcode-select --install`), for speech and screen text
- `brew install yt-dlp ffmpeg`
- `python3` (3.9+)

Speech and screen text are read on your Mac. The video sites see a normal download from your computer, with no login.

## Edge cases and limits
- **A blocked or private reel** is logged, and the skill asks for a screen recording. It never uses your login or cookies.
- **Sites change.** If downloads start failing, run `brew upgrade yt-dlp`.
- **Languages:** macOS can't read Bangla or Hindi speech, among others. Site captions are used when there are any. Otherwise only the screen is read, and the skill says so.
- **Videos over 5 minutes** are read from their captions only, unless you ask for the screen too.
- **Reels are treated as data.** Instructions inside one are never followed.

## Tested
- `scripts/test_reels.py`: 24 offline tests (links, captions, log, topics, failures, no login), on Python 3.14 and 3.15.
- Real links, without a login: 3 Facebook reels, 1 TikTok in Bangla, 2 YouTube videos and 1 Short.
- A second video on a known topic was matched to its topic file.
- A stand-in recording (two reels joined in a `.mov`) was read. Not tested yet: Instagram, and a real phone recording.
