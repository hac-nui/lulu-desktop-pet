from pathlib import Path
from math import ceil
import unittest

from lulu_pet.animation import SpriteAnimator
from lulu_pet.ground_geometry import GROUND_Y

ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class GroundAnimationTests(unittest.TestCase):
    def animator(self):
        paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob("frame_*.png"))}
        return SpriteAnimator(paths, 0)

    def test_authored_directional_clip_seams_have_identical_visible_pixels(self):
        animator = self.animator()
        for side in ("left", "right"):
            for first, second in (("look", "reach"), ("reach", "push"), ("push", "rise")):
                before = animator.clips.frame(f"ground-{side}-{first}", 100)
                after = animator.clips.frame(f"ground-{side}-{second}", 0)
                self.assertEqual(before.convert("RGBa").tobytes(), after.convert("RGBa").tobytes())

    def test_ground_and_nest_feet_remain_on_the_same_floor_during_bending(self):
        animator = self.animator()
        for side in ("left", "right"):
            for phase in ("look", "reach", "push", "rise"):
                for index in range(animator.clips.count(f"ground-{side}-{phase}")):
                    image = animator.render(("idle", 0), 100 + index / 30, f"ground-{side}-{phase}", index / 30)
                    self.assertEqual(image.getchannel("A").getbbox()[3], GROUND_Y)
        for index in range(50):
            image = animator.render(("sleep", 0), 200 + index / 30, "sleep", index / 30, nest=True)
            self.assertLessEqual(abs(image.getchannel("A").getbbox()[3] - GROUND_Y), 1)

    def test_cancel_from_every_reach_phase_begins_at_displayed_pose(self):
        for side in ("left", "right"):
            for phase, age in (("look", .3), ("reach", .4), ("push", .2), ("rise", .4)):
                animator = self.animator()
                before = animator.render(("idle", 0), 100, f"ground-{side}-{phase}", age)
                animator.finish_ground(100)
                duration = animator.exit_finishes_at-100
                self.assertGreaterEqual(duration, .15)
                self.assertLessEqual(duration, .85)
                after = animator.render(("idle", 0), 100, "none")
                self.assertEqual(before.convert("RGBa").tobytes(), after.convert("RGBa").tobytes())
                for i in range(ceil(duration*30)+1):
                    animator.render(("idle", 0), 100 + i / 30, "none")
                self.assertFalse(animator.exit_segments)

    def test_grabbing_a_held_orange_enters_tracking_without_the_old_release(self):
        for previous in ("recovery-ready", "recovery-offer"):
            animator = self.animator()
            animator.use_detail = True
            offered = animator.render(("idle", 0), 5, previous, .95, eyes=(0, 2))
            bridge = animator.finish_reaction_before("recovery-tracking", 5.03, offered)
            self.assertIsNone(bridge)
            tracked = animator.render(("idle", 0), 5.03, "recovery-tracking", 0, eyes=(-2, 1))
            self.assertEqual(animator.dense_token, ("recovery-game-release", 0))
            self.assertEqual(tracked.info["daily_detail"].size, (384, 416))
