"""Offline tests: no network, API key or third-party packages needed."""

import contextlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "claude-youtube"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL / "execution"))

import fetch_channel_data as channel
import fetch_public_data as public
import fetch_transcript as transcript
import search_competitor_videos as search
from utils import paths, quota_tracker as quota

VID = "dQw4w9WgXcQ"


class TempHome(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "skill"
        patch = mock.patch.dict(os.environ, {"YOUTUBE_SKILL_HOME": str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)
        quota._memory.clear()


class Quota(TempHome):
    def used(self, bucket):
        return quota.check_quota()["buckets"][bucket]["used"]

    def test_search_has_its_own_bucket(self):
        quota.consume_quota("search.list")
        self.assertEqual((self.used("search.list"), self.used("shared")), (1, 0))

    def test_search_limit(self):
        quota.consume_quota("search.list", 100)
        self.assertFalse(quota.check_quota("search.list")["can_execute"])
        self.assertTrue(quota.check_quota("videos.list")["can_execute"])

    def test_one_call_for_fifty_videos_costs_one_unit(self):
        def endpoint(items):
            return types.SimpleNamespace(
                list=lambda **k: types.SimpleNamespace(execute=lambda: {"items": items}))
        found = [{"id": {"videoId": f"v{i}"}, "snippet": {}} for i in range(50)]
        service = types.SimpleNamespace(search=lambda: endpoint(found), videos=lambda: endpoint([]))
        search.search_videos(service, "x", max_results=50)
        self.assertEqual((self.used("search.list"), self.used("shared")), (1, 1))

    def test_unwritable_cache_does_not_crash(self):
        self.home.parent.mkdir(exist_ok=True)
        self.home.write_text("a file where the folder should be")
        quota.consume_quota("videos.list")
        self.assertEqual(self.used("shared"), 1)


class Transcript(TempHome):
    def test_video_ids(self):
        for url in (VID, f"https://youtu.be/{VID}?t=3", f"https://www.youtube.com/live/{VID}?si=1",
                    f"https://www.youtube.com/watch?app=desktop&v={VID}",
                    f"https://m.youtube.com/watch?v={VID}&t=1", f"https://youtube.com/shorts/{VID}"):
            self.assertEqual(transcript.parse_video_id(url), VID, url)
        for bad in ("../../etc/passwd", "--exec=ls", "https://youtube.com/@name", ""):
            self.assertIsNone(transcript.parse_video_id(bad), bad)

    def run_main(self, fmt):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", VID, "--format", fmt]), \
                mock.patch.object(transcript, "fetch_via_ytdlp",
                                  return_value=([{"start": "0", "text": "hello"}], None)), \
                contextlib.redirect_stdout(out):
            transcript.main()
        return json.loads(out.getvalue())

    def test_cache_respects_format(self):
        self.assertNotIn("segments", self.run_main("text"))
        second = self.run_main("segments")
        self.assertTrue(second["_cached"])
        self.assertIn("segments", second)
        self.assertNotIn("text", second)


class PublicData(unittest.TestCase):
    def test_channel_url(self):
        want = "https://www.youtube.com/@name/videos"
        for raw in ("@name", "name", "https://www.youtube.com/@name/shorts", "youtube.com/@name"):
            self.assertEqual(public.channel_url(raw), want)
        for bad in ("https://example.com/@name", "--exec=ls", "a b"):
            self.assertNotIn("exec=", public.channel_url(bad) or "")
            self.assertIsNone(public.channel_url(bad), bad)

    def test_summary_ignores_fresh_videos_in_mean(self):
        now = 1_000 * public.DAY
        def video(views, age):
            return {"id": "x", "view_count": views, "duration": 60, "timestamp": now - age * public.DAY}
        result = public.summarise([video(100, 30)] * 9 + [video(1100, 30), video(5, 1)], now)
        self.assertEqual((result["mean_views"], result["median_views"]), (200, 100))
        self.assertEqual(result["outliers"], 1)
        self.assertEqual(public.summarise([])["video_count"], 0)

    def test_missing_ytdlp_is_reported(self):
        with mock.patch.object(public.shutil, "which", return_value=None):
            self.assertIn("not installed", public.fetch_search("x", 1)["error"])


class Secrets(TempHome):
    def test_token_is_private(self):
        path = self.home / "oauth_token.json"
        paths.write_private(path, "{}")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


class SkillFiles(unittest.TestCase):
    def test_frontmatter_follows_open_spec(self):
        head = (SKILL / "SKILL.md").read_text().split("---\n")[1]
        keys = set(re.findall(r"^([\w-]+):", head, re.M))
        self.assertLessEqual({"name", "description"}, keys)
        self.assertLessEqual(keys, {"name", "description", "license", "compatibility",
                                    "metadata", "allowed-tools"})
        self.assertLess(len(head), 1024)
        self.assertLess(len((SKILL / "SKILL.md").read_text().splitlines()), 500)

    def test_referenced_files_exist(self):
        pattern = r"\b((?:sub-skills|references|templates|execution)/[\w./-]+\.(?:md|py))"
        for md in SKILL.rglob("*.md"):
            for ref in re.findall(pattern, md.read_text()):
                self.assertTrue((SKILL / ref).is_file(), f"{md.name}: {ref}")

    @unittest.skipUnless(os.name == "posix", "bash installer")
    def test_installer_shares_one_copy_and_backs_up(self):
        with tempfile.TemporaryDirectory() as home:
            old = Path(home, ".claude/skills/youtube")
            old.mkdir(parents=True)
            (old / "mine.txt").write_text("keep")
            env = {**os.environ, "HOME": home}
            for _ in range(2):
                subprocess.run(["bash", str(ROOT / "install.sh")], env=env, check=True,
                               capture_output=True)
            shared = Path(home, ".agents/skills/youtube")
            self.assertTrue((shared / "SKILL.md").is_file())
            self.assertEqual(old.resolve(), shared.resolve())
            kept = list(Path(home, ".config/youtube-skill/backups").rglob("mine.txt"))
            self.assertEqual(len(kept), 1)
            subprocess.run(["bash", str(ROOT / "uninstall.sh")], env=env, check=True,
                           capture_output=True)
            self.assertFalse(shared.exists() or old.is_symlink())


if __name__ == "__main__":
    unittest.main()
