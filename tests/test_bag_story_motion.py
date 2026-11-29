"""Regression checks for the authored bag joins and leaf ownership."""

from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.gesture_exit import gesture_exit


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"
BAG_CLIPS = {"act-bag": 48, "act-bag_search": 30, "act-wrong_item": 36, "act-stow": 24}


def visible(frame):
    return frame.convert("RGBa").tobytes()


def actor(*, baked_prop=True):
    paths = {folder.name: sorted(folder.glob("frame_*.png")) for folder in ASSETS.iterdir() if folder.is_dir()}
    animator = SpriteAnimator(paths, 100)
    if not baked_prop:
        for name in ("act-wrong_item", "act-stow"):
            animator.clips.specs[name]["baked_prop"] = False
    return animator


class BagStoryMotionTests(unittest.TestCase):
    def test_all_authored_counts_and_joins(self):
        library = actor().clips
        with Image.open(ASSETS / "idle/frame_001.png") as frame:
            neutral = visible(frame.convert("RGBA"))
        for name, count in BAG_CLIPS.items():
            self.assertEqual(library.count(name), count)
            self.assertEqual(library.frame(name, 9).info["lulu_frame"], (name, count - 1))
        for name, age in (("act-bag", 0), ("act-bag", 9), ("act-bag_search", 0), ("act-stow", 9)):
            self.assertEqual(visible(library.frame(name, age)), neutral)
        for previous, next_clip in (("act-bag_search", "act-wrong_item"), ("act-wrong_item", "act-stow")):
            self.assertEqual(visible(library.frame(previous, 9)), visible(library.frame(next_clip, 0)))

    def test_baked_leaf_has_one_owner_and_legacy_overlay_still_works(self):
        for action, age in (("wrong_item", .5), ("stow", .1)):
            with self.subTest(action=action):
                def render(baked, prop):
                    return visible(actor(baked_prop=baked).render(("idle", 0), 100 + age, action,
                                                                 age, prop=prop))

                authored = render(True, None)
                self.assertEqual(render(True, 1), authored)
                self.assertNotEqual(render(False, 1), authored)

    def test_interrupted_reveal_chooses_a_continuous_route_to_neutral(self):
        library = actor().clips
        for start, next_clip in ((10, "act-bag_search"), (21, "act-stow")):
            with self.subTest(start=start):
                name = "act-wrong_item"
                first = library.frame(name, start / 30)
                release = gesture_exit(library, "wrong_item", (name, start), "body_tap", 100, first)
                self.assertIs(release.frame(library, 100)[0], first)
                (_, _, last), (turn, entry, end) = release.segments
                self.assertEqual(turn, next_clip)
                self.assertEqual(visible(library.frame(name, last / 30)), visible(library.frame(turn, entry / 30)))
                final = release.frame(library, release.end + 1e-6)
                self.assertEqual(final[1], (turn, end))
                self.assertEqual(visible(final[0]), visible(library.frame("act-bag", 0)))
        self.assertIsNone(gesture_exit(library, "wrong_item", ("act-wrong_item", 35), "stow", 100, None))


if __name__ == "__main__":
    unittest.main()
