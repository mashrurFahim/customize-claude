"""Run: python3 test_timeline.py   (needs git; uses only temporary folders)"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import timeline as t  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name).resolve() / "demo-app"
        self.dir.mkdir()
        self.addCleanup(self.tmp.cleanup)

    def git(self, *args, when="2026-01-10T12:00:00+00:00", author=None):
        env = dict(os.environ, GIT_AUTHOR_DATE=author or when, GIT_COMMITTER_DATE=when, GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(["git", "-C", str(self.dir), "-c", "user.name=Ann Person", "-c", "user.email=ann@example.com",
                               *args], env=env, check=True, capture_output=True, text=True).stdout

    def put(self, path, text="x\n"):
        p = self.dir / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg, when, author=None):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg, when=when, author=author)

    def run_it(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(HERE / "timeline.py"), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def collect(self, *args, today="2026-05-01"):
        out = self.run_it("collect", self.dir, "--today", today, *args)
        return out, json.loads(Path(out.split("FACTS FILE: ")[1].splitlines()[0]).read_text())

    def sample(self):
        self.git("init", "-q", "-b", "main")
        self.put("src/pages/Home.tsx", "a\nb\nc\n")
        self.put("package-lock.json", "1\n" * 500)
        self.put("node_modules/x/index.js", "1\n" * 500)
        self.commit("Add home page", "2026-01-10T12:00:00+00:00")
        self.put("src/pages/Login.tsx", "a\nb\n")
        self.put("CHANGELOG.md", "# 1.0\n- Sign-in added for staff\n")
        self.commit("File changes", "2026-02-03T12:00:00+00:00")
        self.git("tag", "v1.0", when="2026-02-03T12:00:00+00:00")
        (self.dir / "src/pages/Home.tsx").unlink()
        self.commit("Drop the old home page", "2026-04-20T12:00:00+00:00")


class Collect(Base):
    def test_months_sizes_and_gap(self):
        self.sample()
        out, f = self.collect()
        self.assertEqual([m["month"] for m in f["months"]], ["2026-01", "2026-02", "2026-03", "2026-04"])
        self.assertEqual([m["lines"] for m in f["months"]], [3, 5, 5, 2])
        self.assertEqual([m["screens"] for m in f["months"]], [1, 2, 2, 1])
        self.assertFalse(f["months"][2]["active"])
        self.assertEqual((f["start"], f["last"], f["status"]), ("2026-01-10", "2026-04-20", "running"))
        self.assertIn("Sign-in added for staff", out)
        self.assertIn("releases: v1.0", out)
        self.assertNotIn("File changes", out)

    def test_status_ages(self):
        self.sample()
        self.assertEqual(self.collect(today="2026-07-20")[1]["status"], "quiet")
        self.assertEqual(self.collect(today="2027-07-20")[1]["status"], "stopped")

    def test_no_names_or_emails(self):
        self.sample()
        out, f = self.collect()
        for s in ("ann@", "Ann Person"):
            self.assertNotIn(s, out + json.dumps(f))
        self.assertEqual(f["people"], 1)

    def test_merge_counts_once(self):
        self.sample()
        self.git("switch", "-q", "-c", "side")
        self.put("src/a.ts", "1\n2\n")
        self.commit("Add a", "2026-04-21T12:00:00+00:00")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "side", "-m", "Merge side", when="2026-04-22T12:00:00+00:00")
        self.assertEqual(self.collect()[1]["months"][-1]["lines"], 4)

    def test_rebased_history_keeps_author_months(self):
        self.git("init", "-q", "-b", "main")
        for m in ("01", "02"):
            self.put("a%s.py" % m)
            self.commit("Work " + m, "2026-04-20T12:00:00+00:00", author="2026-%s-10T12:00:00+00:00" % m)
        self.assertEqual([m["month"] for m in self.collect()[1]["months"]], ["2026-01", "2026-02"])

    def test_since_keeps_running_totals(self):
        self.sample()
        f = self.collect("--since", "2026-04")[1]
        self.assertEqual([(m["month"], m["lines"]) for m in f["months"]], [("2026-04", 2)])
        self.assertEqual(f["start"], "2026-01-10")

    def test_scope(self):
        self.sample()
        self.put("api/x.py", "1\n")
        self.commit("Add api", "2026-04-25T12:00:00+00:00")
        f = self.collect("--scope", "api")[1]
        self.assertEqual((f["start"], f["months"][0]["lines"], f["project"]), ("2026-04-25", 1, "api"))
        self.run_it("collect", self.dir, "--scope", "../..", ok=False)

    def test_newer_branch_warning(self):
        self.sample()
        self.git("switch", "-q", "-c", "next")
        self.commit("Newer", "2026-06-20T12:00:00+00:00")
        self.git("switch", "-q", "main")
        self.assertIn("Branch next has newer work", self.collect()[0])

    def test_uncommitted_files_warning(self):
        self.sample()
        self.put("src/new.ts")
        self.put("node_modules/y.js")
        self.assertIn("1 new code or document file is not committed yet", self.collect()[0])

    def test_shallow_warning(self):
        self.sample()
        src, self.dir = self.dir, self.dir.parent / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", src.as_uri(), str(self.dir)], check=True, capture_output=True)
        self.assertIn("Shallow clone", self.collect()[0])

    def test_no_git_and_empty(self):
        self.put("notes/2026-02-14-kickoff.md")
        self.put("main.py", "1\n2\n")
        os.utime(self.dir / "main.py", (1775000000, 1775000000))
        out, f = self.collect(today="2027-01-01")
        self.assertEqual(f["source"], "files")
        self.assertIn("No git history", out)
        self.assertEqual(f["months"][0]["month"], "2026-02")

    def test_empty_folder_and_home_refused(self):
        self.run_it("collect", self.dir, ok=False)
        self.run_it("collect", Path.home(), ok=False)
        self.run_it("collect", "/", ok=False)


class Security(Base):
    def snapshot(self):
        return {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in self.dir.rglob("*")}

    def test_project_is_not_changed(self):
        self.sample()
        before = self.snapshot()
        self.collect()
        self.assertEqual(before, self.snapshot())

    def test_repo_config_cannot_run_programs(self):
        self.sample()
        mark = self.dir.parent / "ran"
        evil = self.dir.parent / "evil.sh"
        evil.write_text("#!/bin/sh\ntouch '%s'\ncat \"$1\" 2>/dev/null\n" % mark)
        evil.chmod(0o755)
        self.put(".gitattributes", "*.tsx diff=evil\n*.md diff=evil\n* filter=evil\n")
        self.commit("attrs", "2026-04-21T12:00:00+00:00")
        for k in ("core.fsmonitor", "diff.external", "diff.evil.textconv", "diff.evil.command", "filter.evil.clean", "gpg.program", "core.pager"):
            self.git("config", k, str(evil))
        self.git("config", "log.showSignature", "true")
        self.put("src/pages/Login.tsx", "edited, not committed\n")
        mark.unlink(missing_ok=True)
        self.collect()
        self.assertFalse(mark.exists())

    def test_ref_is_not_an_option(self):
        self.sample()
        target = self.dir.parent / "pwned"
        self.run_it("collect", self.dir, "--ref=--output=%s" % target, ok=False)
        self.assertFalse(target.exists())

    def test_secrets_redacted_in_digest(self):
        self.sample()
        key = "sk-" + "abcd1234" * 4
        self.put("CHANGELOG.md", "- Rotated key %s for bob@corp.com\n- Set password: hunter2abc on the server\n" % key)
        self.put(".env", "TOKEN=topsecretvalue\n")
        self.commit("Use token=%s now, call +44 7700 900123" % key, "2026-04-21T12:00:00+00:00")
        out, f = self.collect()
        for bad in (key, "bob@corp.com", "hunter2abc", "topsecretvalue", "900123"):
            self.assertNotIn(bad, out + json.dumps(f))

    def test_clean(self):
        self.assertEqual(t.clean("Release 2026-01-02 done"), "Release 2026-01-02 done")
        self.assertEqual(t.clean("a\x1b[31mb\u202ec\nd"), "ab c d")
        self.assertEqual(t.clean("feat: StudentAttendanceOverviewScreen"), "feat: StudentAttendanceOverviewScreen")
        self.assertNotIn("pw", t.clean("https://user:pw@host/x"))
        self.assertNotIn("AKIA", t.clean("AKIA" + "ABCDEFGH12345678"))


class Report(Base):
    def story(self, **kw):
        s = dict(summary="A demo.", months={m: dict(headline="Did <b>things</b>", text="Built a | b.") for m in
                                            ("2026-01", "2026-02", "2026-04")}, **kw)
        p = self.dir.parent / "story.json"
        p.write_text(json.dumps(s))
        return p

    def facts(self):
        self.sample()
        out = self.collect()[0]
        return out.split("FACTS FILE: ")[1].splitlines()[0]

    def test_markdown_gap_and_escaping(self):
        out = self.run_it("report", self.facts(), self.story())
        self.assertIn("| January 2026 | 1 | 3 |", out)
        self.assertIn("**March 2026:** no work", out)
        self.assertNotIn("<b>", out.replace("\\<b\\>", ""))
        self.assertIn("not when it went live", out)

    def test_story_must_match_months(self):
        facts, story = self.facts(), self.story()
        s = json.loads(story.read_text())
        s["months"]["2026-03"] = dict(headline="Invented", text="Nothing.")
        del s["months"]["2026-01"]
        story.write_text(json.dumps(s))
        out = self.run_it("report", facts, story, ok=False)
        self.assertIn("Missing: 2026-01", out)
        self.assertIn("2026-03", out)

    def test_finished_only_when_not_running(self):
        f = dict(status="running", start="2026-01-01", last="2026-04-01")
        self.assertTrue(t.status_line(f, dict(finished=True)).startswith("Running"))
        self.assertTrue(t.status_line(dict(f, status="stopped"), dict(finished=True)).startswith("Finished"))
        self.assertTrue(t.status_line(dict(f, status="stopped"), {}).startswith("Stopped"))

    def test_save_never_overwrites(self):
        facts, story, out = self.facts(), self.story(), self.dir.parent / "out"
        self.run_it("report", facts, story, "--save", out)
        self.run_it("report", facts, story, "--save", out)
        self.assertEqual(len(list(out.glob("*.md"))), 2)

    def test_html_is_escaped_and_self_contained(self):
        f, s = json.loads(Path(self.facts()).read_text()), json.loads(self.story().read_text())
        page = t.to_html(f, s, t.build_rows(f, s))
        self.assertIn("&lt;b&gt;things", page)
        for bad in ("<script", "http://", "https://", "src="):
            self.assertNotIn(bad, page)


class Classify(unittest.TestCase):
    def test_screens(self):
        for p in ("src/pages/Home.tsx", "app/settings/page.tsx", "feature/home/HomeScreen.kt", "src/routes/a/+page.svelte",
                  "templates/about.html", "lib/login_screen.dart"):
            self.assertTrue(t.is_screen(p), p)
        for p in ("src/components/Button.tsx", "src/pages/Home.test.tsx", "node_modules/a/pages/x.tsx", "src/pages/home.css",
                  "index.html", "src/pages/_app.tsx", "README.md"):
            self.assertFalse(t.is_screen(p), p)

    def test_spread(self):
        self.assertEqual(t.spread(list(range(10)), 4), [0, 3, 6, 9])
        self.assertEqual(t.spread([1, 2], 4), [1, 2])

    def test_months(self):
        self.assertEqual(list(t.month_range("2025-11", "2026-02")), ["2025-11", "2025-12", "2026-01", "2026-02"])
        self.assertEqual(t.parse_iso("2026-01-02T03:04:05Z").tzinfo.utcoffset(None), dt.timedelta(0))


if __name__ == "__main__":
    unittest.main()
