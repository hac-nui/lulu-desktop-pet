from dataclasses import replace
import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action


class SignatureReactionTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown

    def tick(self, now):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
            self.window._advance_state()
        self.root.after_cancel(self.window.state_job)

    def test_comfortable_pet_has_bounded_happy_wiggle(self):
        self.window.companion = replace(self.window.companion, action=Action.CUDDLE, started_at=0, strokes=2)
        self.tick(2)
        self.assertEqual(self.window.companion.action, Action.HAPPY_WIGGLE)
        self.tick(4)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_repeated_comfortable_pet_has_shy_glance(self):
        self.window.companion = replace(self.window.companion, action=Action.CUDDLE, started_at=0, strokes=4)
        self.tick(2)
        self.assertEqual(self.window.companion.action, Action.SHY_GLANCE)
        self.tick(4)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_feeding_finishes_without_replaying_a_separate_reaction(self):
        self.window.companion = replace(self.window.companion, action=Action.FEED, started_at=0)
        self.tick(6)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_work_mode_feeding_and_touch_finish_without_a_separate_reaction(self):
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.companion = replace(self.window.companion, action=Action.WORK_CUDDLE, started_at=0, strokes=4)
        self.tick(2)
        self.assertEqual(self.window.companion.action, Action.NONE)
        self.window.companion = replace(self.window.companion, action=Action.FEED, started_at=0)
        self.tick(6)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_quiet_mode_still_suppresses_signature_reactions(self):
        self.window.state = replace(self.window.state, quiet_mode=True)
        self.window.companion = replace(self.window.companion, action=Action.CUDDLE, started_at=0, strokes=4)
        self.tick(2)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_signature_clips_are_nonempty(self):
        for action in (Action.HAPPY_WIGGLE, Action.SHY_GLANCE, Action.PROUD_ORANGE):
            with self.subTest(action=action):
                frame = self.window.animator._dense_frame(action.value, 0.3)
                self.assertIsNotNone(frame)
                self.assertIsNotNone(frame.getbbox())

    def test_signature_reactions_move_and_return_without_visible_join_jumps(self):
        idle = self.window.animator.clips.frame("rest-look", 0).convert("RGBa").tobytes()
        for action, duration, joins in ((Action.HAPPY_WIGGLE, 1.8, (0.6, 1.2)),
                                        (Action.SHY_GLANCE, 1.2, ()),
                                        (Action.PROUD_ORANGE, 1.0, (0.38, 0.62))):
            with self.subTest(action=action):
                animate = self.window.animator._dense_frame
                visible = lambda age: animate(action.value, age).convert("RGBa").tobytes()
                self.assertEqual(visible(0), idle)
                for join in joins:
                    self.assertEqual(visible(join - 0.001), visible(join))
                self.assertEqual(visible(duration), idle)

    def test_signature_reactions_reach_the_authored_key_poses(self):
        for action, age, clip, clip_age in ((Action.HAPPY_WIGGLE, 1.2 + 8 / 30, "dance-cheer-short", 8 / 30),
                                            (Action.SHY_GLANCE, 0.6, "rest-look", 0.6),
                                            (Action.PROUD_ORANGE, 0.5, "touch-relax-exit", 0.0)):
            with self.subTest(action=action):
                actual = self.window.animator._dense_frame(action.value, age).convert("RGBa").tobytes()
                expected = self.window.animator.clips.frame(clip, clip_age).convert("RGBa").tobytes()
                self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
