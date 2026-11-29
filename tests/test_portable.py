import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from tools.build_portable import build_portable


ROOT = Path(__file__).resolve().parents[1]


class PortableTests(unittest.TestCase):
    def test_archive_contains_only_runtime_art_and_launchers(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "lulu.zip"
            count = build_portable(ROOT, archive_path)
            with ZipFile(archive_path) as archive:
                names = archive.namelist()
                self.assertEqual(count, len(names))
                self.assertIsNone(archive.testzip())
                self.assertIn("Lulu-Windows/Start-Lulu.cmd", names)
                self.assertIn("Lulu-Windows/Setup-Lulu.cmd", names)
                self.assertIn("Lulu-Windows/requirements.txt", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/animation.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/fetch_game.py", names)
                self.assertIn("Lulu-Windows/assets/lulu/playful-art-manifest.json", names)
                self.assertIn("Lulu-Windows/assets/lulu/props/frame_001.png", names)
                self.assertIn("Lulu-Windows/Install-CodexLulu.cmd", names)
                self.assertIn("Lulu-Windows/src/main.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/life_reminders.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/behavior_options.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/reminder_preview.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/speech.py", names)
                self.assertIn("Lulu-Windows/assets/lulu/story-art-manifest.json", names)
                self.assertIn("Lulu-Windows/assets/lulu/clips/story-cup-steady.webp", names)
                self.assertIn("Lulu-Windows/assets/lulu/life-reminders-art-manifest.json", names)
                self.assertIn("Lulu-Windows/assets/lulu/clips/drink-sip.webp", names)
                self.assertIn("Lulu-Windows/assets/codex/lulu/spritesheet.webp", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/companion.py", names)
                self.assertIn("Lulu-Windows/src/lulu_pet/preferences.py", names)
                self.assertIn("Lulu-Windows/assets/lulu/lively-art-manifest.json", names)
                for clip, count in {"petting": 6, "feeding": 8, "gaze": 8, "sleep": 8,
                                    "highfive": 6, "adjust_hat": 6, "protect_hat": 6,
                                    "full": 6, "attention": 4}.items():
                    packaged = [p for p in names if p.startswith(f"Lulu-Windows/assets/lulu/{clip}/frame_")]
                    self.assertEqual(len(packaged), count)
                manifest_bytes = archive.read("Lulu-Windows/assets/codex/lulu/pet.json")
                self.assertFalse(manifest_bytes.startswith(b"\xef\xbb\xbf"))
                self.assertEqual(json.loads(manifest_bytes)["displayName"], "水豚噜噜")
                self.assertEqual(json.loads(manifest_bytes)["spriteVersionNumber"], 2)
                self.assertFalse(any(".git/" in p or "__pycache__" in p or ".env" in p for p in names))
                self.assertFalse(any(p.endswith("settings.json") or ".venv/" in p for p in names))
            original = archive_path.read_bytes()
            with self.assertRaises(FileExistsError):
                build_portable(ROOT, archive_path)
            self.assertEqual(archive_path.read_bytes(), original)

    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell pet installer")
    def test_installer_is_idempotent_and_backs_up_only_lulu(self):
        with tempfile.TemporaryDirectory() as folder:
            pets_root = Path(folder) / "pets"
            other = pets_root / "other" / "pet.json"
            other.parent.mkdir(parents=True)
            other.write_text('original other pet', encoding="utf-8")

            def install():
                result = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                     str(ROOT / "tools" / "Install-CodexLulu.ps1"), "-PetsRoot", str(pets_root)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            install()
            target = pets_root / "lulu" / "pet.json"
            expected = (ROOT / "assets" / "codex" / "lulu" / "pet.json").read_bytes()
            self.assertEqual(target.read_bytes(), expected)
            install()
            backups = Path(folder) / "pet-backups"
            self.assertFalse(backups.exists())
            target.write_text('older lulu manifest', encoding="utf-8")
            install()
            self.assertEqual(target.read_bytes(), expected)
            backup_manifests = list(backups.glob("lulu-*/pet.json"))
            self.assertEqual(len(backup_manifests), 1)
            self.assertEqual(backup_manifests[0].read_text(encoding="utf-8"), 'older lulu manifest')
            self.assertEqual(other.read_text(encoding="utf-8"), 'original other pet')


if __name__ == "__main__":
    unittest.main()
