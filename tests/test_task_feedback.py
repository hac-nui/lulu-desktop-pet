import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from lulu_pet.life_reminders import ReminderOptions
from lulu_pet.preferences import Preferences, load_preferences, save_preferences, seed_preview_profile
from lulu_pet.single_instance import DesktopInstance
from lulu_pet.task_feedback import TaskFeedback
from lulu_pet.version import PROFILE_DIRECTORY


class TaskFeedbackTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell task feedback bridge")
    def test_cli_pipeline_preserves_output_and_reports_a_short_reply_before_done(self):
        source = Path(__file__).resolve().parents[1]
        payload = [
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "sample text"}},
            {"type": "turn.completed"},
        ]
        lines = [json.dumps(e, separators=(",", ":")) for e in payload]
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"LOCALAPPDATA": folder}):
            guard = DesktopInstance()
            self.assertTrue(guard.acquire())
            try:
                reader = TaskFeedback(guard.path.parent)
                env = {**os.environ, "LULU_TEST_SINK": str(source / "tools/Show-LuluTask.ps1")}
                ps = Path(env["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                result = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command",
                    "$events = [Console]::In.ReadToEnd() -split '[\\r\\n]+'; "
                    "$events | Where-Object { $_ } | & $env:LULU_TEST_SINK"],
                    input="\n".join(lines), text=True, capture_output=True, env=env, timeout=12)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), lines)
                self.assertEqual(len(list(reader.inbox.iterdir())), 3)
                self.assertTrue(all(p.stat().st_size == 0 for p in reader.inbox.iterdir()))
                reader.poll(5)
                self.assertEqual(reader.pose(5)[0], "talking")
                self.assertEqual(reader.pose(6.2)[0], "happy")
                self.assertIsNone(reader.pose(9))
                interrupted = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command",
                    "[Console]::In.ReadToEnd() | & $env:LULU_TEST_SINK"],
                    input=lines[0], text=True, capture_output=True, env=env, timeout=12)
                self.assertEqual(interrupted.returncode, 0, interrupted.stderr)
                self.assertEqual(interrupted.stdout.splitlines(), [lines[0]])
                reader.poll(11)
                self.assertEqual(reader.pose(11)[0], "failed")
            finally:
                guard.close()

    def test_stale_and_concurrent_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            ms = int(time.time() * 1000)
            reader = TaskFeedback(Path(folder), started_ms=ms)
            def mark(stamp, session, seq, phase):
                (reader.inbox / f"{stamp:013}-{session * 32}-{seq:08}-{phase}.evt").touch()
            mark(ms-1, "a", 1, "talking")
            reader.poll(1, wall_ms=ms)
            self.assertIsNone(reader.pose(1))
            mark(ms, "a", 2, "thinking")
            mark(ms, "b", 1, "thinking")
            reader.poll(2, wall_ms=ms)
            self.assertEqual(reader.pose(2)[0], "thinking")
            mark(ms+900, "b", 2, "failed")
            reader.poll(3, wall_ms=ms+900)
            self.assertEqual(reader.pose(3)[0], "failed")
            reader.poll(7, wall_ms=ms+4900)
            self.assertEqual(reader.pose(7)[0], "thinking")

    def test_preview_inherits_reminders_only_before_its_first_save(self):
        with tempfile.TemporaryDirectory() as folder:
            official = Path(folder) / "LuluPet" / "settings.json"
            preview = Path(folder) / PROFILE_DIRECTORY / "settings.json"
            old = Preferences(quiet_mode=True, life_reminders=ReminderOptions(water_minutes=46, toilet_minutes=59))
            save_preferences(official, old)
            original = official.read_bytes()
            seed_preview_profile(preview)
            self.assertEqual(load_preferences(preview), old)
            save_preferences(preview, Preferences())
            seed_preview_profile(preview)
            self.assertEqual(load_preferences(preview), Preferences())
            self.assertEqual(official.read_bytes(), original)
