"""Regression coverage for the local arm edits and their shared handoffs."""

from pathlib import Path
import unittest

from lulu_pet.clip_library import ClipLibrary


CLIPS = Path(__file__).resolve().parents[1] / "assets/lulu/clips"
PROTECTED = {
    "crying": (72, 88, (86, 100, 104, 111)),
    "failed": (72, 112, (86, 101, 105, 111)),
    "talking": (45, 96, (79, 87, 104, 104)),
}


def visible(tile):
    return tile.convert("RGBa").tobytes()


class ExpressionArmAssetTests(unittest.TestCase):
    def test_motion7_preserves_expression_features_and_all_join_anchors(self):
        library = ClipLibrary(CLIPS)
        for mood, (count, face_bottom, mouth) in PROTECTED.items():
            name = f"expression-{mood}"
            original = library._decode(name, f"{name}.webp", count)
            revised = library._decode(name, f"{name}-motion7.webp", count)
            feet = (0, 166, 192, 208)
            pouch_eyes = (54, 147, 69, 155)
            face = (0, 0, 192, face_bottom)
            changed = 0
            with self.subTest(mood=mood):
                self.assertEqual(len(revised), count)
                for before, after in zip(original, revised, strict=True):
                    changed += visible(before) != visible(after)
                    for area in (face, mouth, feet, pouch_eyes):
                        self.assertEqual(visible(before.crop(area)), visible(after.crop(area)), (mood, area))
                self.assertGreaterEqual(changed, 10)
                self.assertGreater(len({visible(tile.crop((35, 98, 160, 156))) for tile in revised}), 20)
                anchors = [round(k * (count - 1) / 4) for k in range(5)]
                for slot, index in enumerate(anchors):
                    self.assertEqual(visible(original[index]), visible(revised[index]), (mood, index))
                    for target in ("waiting", "crying", "angry", "happy", "thinking", "talking", "failed"):
                        if target == mood:
                            continue
                        joined = library.frame(f"join-{mood}-{target}", slot * 7 / library.fps)
                        self.assertEqual(visible(joined), visible(revised[index]), (mood, index, target))
                        incoming = library.frame(f"join-{target}-{mood}", (slot * 7 + 6) / library.fps)
                        self.assertEqual(visible(incoming), visible(revised[0]), (mood, slot, target))
