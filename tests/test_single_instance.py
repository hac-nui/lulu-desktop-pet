import unittest
from pathlib import Path
import tempfile

from lulu_pet.single_instance import DesktopInstance


class SingleInstanceTests(unittest.TestCase):
    def test_restore_is_idempotent_and_does_not_release_the_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            first = DesktopInstance(Path(folder) / "run.lock")
            second = DesktopInstance(first.path)
            try:
                self.assertTrue(first.acquire())
                self.assertFalse(first.consume_restore())
                second.request_restore()
                second.request_restore()
                self.assertTrue(first.consume_restore())
                self.assertFalse(first.consume_restore())
                self.assertFalse(second.acquire())
            finally:
                first.close()

    def test_lock_blocks_duplicates_and_releases_ownership_when_file_remains(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.lock"
            first, second, third = DesktopInstance(path), DesktopInstance(path), DesktopInstance(path)
            try:
                self.assertTrue(first.acquire())
                self.assertFalse(second.acquire())
                first.close()
                self.assertTrue(path.exists())
                self.assertTrue(third.acquire())
            finally:
                first.close()
                second.close()
                third.close()

    def test_close_is_idempotent_and_the_handle_can_be_reacquired(self):
        with tempfile.TemporaryDirectory() as folder:
            guard = DesktopInstance(Path(folder) / "run.lock")
            try:
                self.assertTrue(guard.acquire())
                self.assertTrue(guard.acquire())
                guard.close()
                guard.close()
                self.assertTrue(guard.acquire())
            finally:
                guard.close()
