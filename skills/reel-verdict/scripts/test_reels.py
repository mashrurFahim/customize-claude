#!/usr/bin/env python3
"""Offline tests for reels.py: no network, no Mac tools needed."""
import contextlib
import datetime as dt
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import reels


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name) / "reels"
        patch = mock.patch.dict(os.environ, {"REELS_DIR": str(self.dir)})
        patch.start()
        self.addCleanup(patch.stop)
        for name, value in (("SHEETS", Path(temp.name) / "sheets"), ("CONFIG", Path(temp.name) / "c" / "config.json")):
            p = mock.patch.object(reels, name, value)
            p.start()
            self.addCleanup(p.stop)

    def go(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = reels.main(list(args))
        return code, out.getvalue()

    def rows(self):
        return reels.load_log(self.dir)

    def fake_site(self, info=None, captions="Claude Code skills", error="ERROR: login required"):
        def answer(args, url):
            if "-J" in args:
                return subprocess.CompletedProcess(args, 0 if info else 1, json.dumps(info), "" if info else error)
            out = Path(args[args.index("-o") + 1]).parent
            if "--skip-download" in args and captions:
                (out / "caps.en.vtt").write_text("WEBVTT\n\n00:00.0 --> 00:01.0\n" + captions, encoding="utf-8")
            return subprocess.CompletedProcess(args, 1, "", error)
        patch = mock.patch.object(reels, "yt_dlp", side_effect=answer)
        self.addCleanup(patch.stop)
        return patch.start()


INFO = {"title": "A | tip", "uploader": "Sam", "upload_date": "20261201", "duration": 900, "language": "en",
        "description": "Use skills", "automatic_captions": {"en-orig": [], "bn": []}}
YT = "https://www.youtube.com/watch?v=abcdefghijk"


class Links(unittest.TestCase):
    def test_ids_and_clean_links(self):
        for url, reel_id in {
            "https://www.facebook.com/reel/123?mibextid=x": "fb-123",
            "https://m.facebook.com/watch/?v=123&_rdr": "fb-123",
            "https://www.facebook.com/some.page/videos/123/": "fb-123",
            "https://www.instagram.com/reel/Ab_-9/?igsh=z": "ig-Ab_-9",
            "https://www.instagram.com/someone/reel/Ab_-9/": "ig-Ab_-9",
            "https://www.tiktok.com/@a.b/video/77?lang=en&q=AI": "tt-77",
            "https://youtu.be/abcdefghijk?t=3": "yt-abcdefghijk",
            "https://youtube.com/shorts/abcdefghijk?si=x": "yt-abcdefghijk",
            YT + "&t=1": "yt-abcdefghijk",
        }.items():
            found, link = reels.identify(url)
            self.assertEqual(found, reel_id, url)
            self.assertNotRegex(link, r"mibextid|igsh|si=|lang=|t=")

    def test_share_links_need_following(self):
        for url in ("https://vm.tiktok.com/ZM1/", "https://fb.watch/a/", "https://www.facebook.com/share/r/1Ab/"):
            self.assertIsNone(reels.identify(url)[0])

    def test_lookalike_host_is_not_trusted(self):
        self.assertIsNone(reels.identify("https://notfacebook.com/reel/123")[0])

    def test_refuses_what_is_not_a_link(self):
        for bad in ("hello", "--exec=rm", "file:///etc/passwd"):
            with self.assertRaises(reels.Problem):
                reels.identify(bad)


class Text(unittest.TestCase):
    def test_captions_lose_times_tags_and_repeats(self):
        raw = "WEBVTT\nKind: captions\n\n1\n00:00.0 --> 00:01.0\nhello <c>there</c>\n\n00:01.0 --> 00:02.0\nhello there\nfriend"
        self.assertEqual(reels.vtt_text(raw), "hello there friend")

    def test_picks_one_track_in_the_spoken_language(self):
        pick = reels.pick_captions
        self.assertEqual(pick({"subtitles": {"ben-BD": []}}), ("ben-BD", False))
        self.assertEqual(pick({"language": "en-US", "automatic_captions": {"bn": [], "en-orig": []}}), ("en-orig", True))
        self.assertEqual(pick({"language": "en", "subtitles": {"fr": [], "en": []}}), ("en", False))
        self.assertEqual(pick({"subtitles": {"fr": []}, "automatic_captions": {"en-orig": []}}), ("en-orig", True))
        self.assertEqual(pick({"subtitles": {"live_chat": []}}), (None, False))

    def test_finds_scripts_the_mac_cannot_read(self):
        self.assertEqual(reels.foreign_script("ভিডিও তৈরি AI"), "bn")
        self.assertIsNone(reels.foreign_script("Claude Code"))
        self.assertIsNone(reels.foreign_script(""))

    def test_log_cells_cannot_break_the_table(self):
        self.assertEqual(reels.cell("a | b\n<script>[x](y)`"), "a b script x (y)")

    def test_facebook_titles(self):
        self.assertEqual(reels.clean_title({"title": "18K views · 1.9K reactions | Big news | Ben K", "uploader": "Ben K"}),
                         "Big news")


class Reading(Base):
    def test_read_logs_and_saves(self):
        self.fake_site(INFO)
        code, out = self.go("read", YT)
        self.assertEqual(code, 0, out)
        self.assertIn("Claude Code skills", out)
        row = self.rows()[0]
        self.assertEqual((row["ID"], row["Title"], row["Verdict"]), ("yt-abcdefghijk", "A tip", reels.NO_VERDICT))

    def test_blocked_reel_is_still_logged(self):
        self.fake_site(None)
        code, out = self.go("read", "https://www.instagram.com/reel/Abc/")
        self.assertEqual(code, 1)
        self.assertIn("login required", out)
        self.assertEqual(self.rows()[0]["Verdict"], reels.BLOCKED)
        self.assertIn("ig-Abc", self.go("log", "--open")[1])

    def test_one_bad_link_does_not_stop_the_rest(self):
        self.fake_site(INFO)
        code, out = self.go("read", "nonsense", YT)
        self.assertEqual(code, 1)
        self.assertIn("Read 1 of 2", out)

    def test_second_time_is_not_fetched_or_logged_twice(self):
        site = self.fake_site(INFO)
        self.go("read", YT)
        self.go("set", "yt-abcdefghijk", "--verdict", "Nay", "--topic", "skills")
        calls = site.call_count
        out = self.go("read", "https://youtu.be/abcdefghijk")[1]
        self.assertIn("SEEN BEFORE", out)
        self.assertIn("verdict: Nay", out)
        self.assertEqual((site.call_count, len(self.rows())), (calls, 1))

    def test_reading_again_keeps_the_verdict(self):
        self.fake_site(INFO)
        self.go("read", YT)
        self.go("set", "yt-abcdefghijk", "--verdict", "Yay", "--topic", "skills")
        self.go("read", YT, "--again")
        self.assertEqual(self.rows()[0]["Verdict"], "Yay")

    def test_share_link_becomes_one_row(self):
        self.fake_site(INFO)
        with mock.patch.object(reels, "follow", return_value=YT):
            self.go("read", "https://vm.tiktok.com/ZM1/")
            self.go("read", "https://vm.tiktok.com/ZM2/")
        self.assertEqual([r["ID"] for r in self.rows()], ["yt-abcdefghijk"])

    def test_waits_once_when_asked_too_often(self):
        self.fake_site(INFO, captions=None, error="ERROR: HTTP Error 429")
        with mock.patch.object(reels.time, "sleep") as sleep:
            self.go("read", YT)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [0, 60])

    def test_never_uses_a_login(self):
        with mock.patch.object(reels, "run") as run:
            reels.yt_dlp(["-J"], "https://x.test/a")
        command = run.call_args.args[0]
        self.assertFalse([a for a in command if "cookies" in a or "netrc" in a or "username" in a])
        self.assertEqual(command[-2], "--")

    def test_recording_fills_in_a_blocked_reel(self):
        self.fake_site(None)
        self.go("read", "https://www.instagram.com/reel/Abc/")
        movie = self.dir / "rec.mov"
        movie.write_bytes(b"x")
        with mock.patch.multiple(reels, probe=lambda p: (20.0, True, True), speech=lambda *a: "say hello",
                                 screen_text=lambda *a: "[0:00] hi", contact_sheets=lambda *a: []):
            code, out = self.go("read", str(movie), "--for", "ig-Abc")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(self.rows()[0]["Verdict"], reels.NO_VERDICT)
        self.assertIn("instagram.com", self.rows()[0]["Link"])
        self.assertTrue(movie.exists())


class Topics(Base):
    def topic(self, name, keywords, days):
        reels.data_dir()
        day = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        (self.dir / "topics" / (name + ".md")).write_text(
            "---\nkeywords: %s\nverdict: Already have it\nlast_checked: %s\n---\n# %s\n" % (keywords, day, name),
            encoding="utf-8")

    def test_known_topic_is_found_by_whole_words(self):
        self.topic("skills", "skills, SKILL.md", 3)
        self.topic("mods", "mod, mods", 3)
        self.fake_site(INFO)
        out = self.go("read", YT)[1]
        self.assertIn("KNOWN TOPIC: skills: Already have it, checked 3 days ago (matched: skills)", out)
        self.assertNotIn("mods:", out)
        self.assertFalse(reels.matching(reels.load_topics(self.dir), "a modern module"))

    def test_old_topics_are_due(self):
        self.topic("old", "a", 31)
        self.topic("new", "b", 30)
        out = self.go("topics")[1]
        self.assertRegex(out, r"old: .*RECHECK")
        self.assertNotRegex(out, r"new: .*RECHECK")
        self.assertIn("2 topics, 1 to recheck", out)

    def test_topic_without_a_date_is_due(self):
        reels.data_dir()
        (self.dir / "topics" / "x.md").write_text("no header", encoding="utf-8")
        self.assertIn("RECHECK", self.go("topics")[1])


class Log(Base):
    def test_several_reels_in_one_recording(self):
        reels.data_dir()
        reels.upsert(self.dir, "file-aa", Link="recording: r.mov")
        self.go("set", "file-aa.2", "--verdict", "Nay", "--title", "Second", "--topic", "t", "--outdated")
        self.assertEqual(self.rows()[1]["Verdict"], "Nay (outdated)")
        self.assertEqual(self.rows()[1]["Link"], "recording: r.mov")

    def test_unknown_id_is_refused(self):
        self.assertEqual(self.go("set", "fb-9", "--verdict", "Yay")[0], 2)

    def test_folder_must_be_chosen_first(self):
        with mock.patch.dict(os.environ):
            del os.environ["REELS_DIR"]
            self.assertEqual(self.go("log")[0], 2)
            self.go("init", str(self.dir / "mine"))
            self.assertEqual(self.go("log")[0], 0)
        self.assertTrue((self.dir / "mine" / "money-ideas.md").exists())


if __name__ == "__main__":
    unittest.main()
