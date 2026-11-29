import tempfile
import unittest
from pathlib import Path

from lulu_pet.asset_loader import MissingFramesError, list_state_frames, validate_required_states


class AssetLoaderTests(unittest.TestCase):
    def test_list_state_frames_returns_sorted_pngs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            idle = root / "idle"
            idle.mkdir()
            (idle / "frame_002.png").write_bytes(b"fake")
            (idle / "frame_001.png").write_bytes(b"fake")
            (idle / "notes.txt").write_text("ignore me", encoding="utf-8")

            frames = list_state_frames(root, "idle")

            self.assertEqual([path.name for path in frames], ["frame_001.png", "frame_002.png"])

    def test_validate_required_states_reports_missing_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "idle").mkdir()
            (root / "idle" / "frame_001.png").write_bytes(b"fake")

            with self.assertRaises(MissingFramesError) as ctx:
                validate_required_states(root, ["idle", "crying"])

            self.assertIn("crying", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
