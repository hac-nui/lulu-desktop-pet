import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, Companion, advance, boop, release_head, stroke_head, touch_head
from lulu_pet.interaction import is_nose


class SoftTouchModelTests(unittest.TestCase):
    def test_comfortable_touch_has_a_finite_pause_and_nuzzle(self):
        state = touch_head(Companion.new(0), 1)
        state = stroke_head(stroke_head(state, 1.3), 1.6)
        state = release_head(state, 2.5)
        self.assertEqual(state.action, Action.CUDDLE)
        self.assertEqual(advance(state, 2.7).action, Action.CUDDLE)
        self.assertEqual(advance(state, 4.3).action, Action.NONE)

    def test_boop_does_not_restart_and_respects_meal_and_sleep(self):
        from lulu_pet.companion import begin, sleep
        state = boop(Companion.new(0), 1)
        self.assertEqual(boop(state, 1.1).started_at, 1)
        eating = begin(state, Action.FEED, 2)
        self.assertEqual(boop(eating, 2.1), eating)
        waking = boop(sleep(state, 3), 4)
        self.assertEqual(waking.action, Action.WAKE)
        self.assertEqual(waking.wake_into, Action.BOOP)

    def test_nose_target_scales_and_seated_contact_moves_down(self):
        for scale in (0.6, 1, 1.4):
            self.assertTrue(is_nose(96*scale, 91*scale, 192*scale, 208*scale))
            self.assertFalse(is_nose(96*scale, 75*scale, 192*scale, 208*scale))
        self.assertTrue(is_nose(96, 126, 192, 208, ("nest-loop", 0)))
        self.assertFalse(is_nose(96, 91, 192, 208, ("nest-loop", 0)))


class SoftTouchWindowTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown
    event = desktop_tests.DesktopWindowV3Tests.event

    def test_small_slow_strokes_work_at_every_size(self):
        for percent in (60, 100, 140):
            start = percent * 10
            self.window._apply_desktop_options(percent, "main", True, False)
            self.root.update_idletasks()
            with patch("lulu_pet.pet_window.time.monotonic", return_value=start):
                self.window._on_press(self.event(96, 75))
            for now, x in ((start+0.5, 100), (start+0.8, 94)):
                with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                    self.window._on_drag(self.event(x, 75))
            with patch("lulu_pet.pet_window.time.monotonic", return_value=start+1.8):
                self.window._on_release(self.event(94, 75))
            self.assertEqual(self.window.companion.action, Action.CUDDLE, percent)

    def test_nose_click_and_drag_takeover(self):
        press = self.event(96, 91)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._on_press(press)
            self.window._on_release(press)
        self.assertEqual(self.window.companion.action, Action.BOOP)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.1):
            self.window._on_press(press)
        self.assertEqual(self.window.companion.started_at, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.2):
            moved = self.event(160, 120)
            self.window._on_drag(moved)
            self.assertTrue(self.window.drag_active)
            self.assertNotEqual(self.window.companion.action, Action.BOOP)
            self.window._on_release(moved)

    def test_release_renderer_starts_from_hand_pose_then_nuzzles(self):
        animator = self.window.animator
        animator.render(("petting", 3), 101.4, "pet", 1.4)
        animator.render(("petting", 3), 101.5, "cuddle", 0)
        self.assertEqual(animator.dense_token[0], "cuddle-join")
        animator.render(("petting", 3), 101.9, "cuddle", 0.4)
        self.assertEqual(animator.dense_token[0], "touch-nuzzle")
        animator.render(("petting", 3), 102.1, "cuddle", 0.6)
        self.assertEqual(animator.dense_token[0], "touch-nuzzle")

    def test_retouch_during_nuzzle_uses_current_pose_exit(self):
        from lulu_pet.companion import begin
        self.window.companion = begin(self.window.companion, Action.CUDDLE, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.8):
            self.window._show_current_frame()
            first=self.window.animator.dense_token
            self.window._on_press(self.event(96, 75))
        self.assertEqual(self.window.companion.action, Action.PET)
        self.assertEqual(self.window.animator.exit_segments[0][:2], first)
        self.assertAlmostEqual(self.window.companion.started_at,self.window.animator.exit_finishes_at)
        self.assertGreater(self.window.companion.started_at,100.8)

    def test_relaxed_hold_keeps_breathing(self):
        animator = self.window.animator
        frames = [animator.render(("petting", 3), 102+i/30, "pet", 2+i/30).tobytes() for i in range(60)]
        self.assertGreater(len(set(frames)), 12)
