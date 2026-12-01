from dataclasses import replace
import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, Companion, begin, release_head, touch_head
from lulu_pet.motion_feel import MotionFeel


class WorkFeelModelTests(unittest.TestCase):
    def test_long_gentle_hold_has_a_warm_release_without_repeated_strokes(self):
        state = touch_head(Companion.new(0), 10)
        self.assertEqual(release_head(state, 10.2).action, Action.RELEASE)
        self.assertEqual(release_head(state, 12).action, Action.CUDDLE)

    def test_press_feedback_is_small_and_returns_without_moving_the_window(self):
        feel = MotionFeel(0)
        values = [feel.sample(i/60, False, (100, 100), pressed=True).squash for i in range(1, 13)]
        self.assertGreater(values[5], 0.003)
        self.assertLess(max(values), 0.02)
        for i in range(13, 100):
            last = feel.sample(i/60, False, (100, 100))
        self.assertLess(abs(last.squash), 0.00001)
        self.assertEqual(feel.position, (100, 100))


class WorkFeelWindowTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown
    event = desktop_tests.DesktopWindowV3Tests.event

    def tick(self, now):
        with patch('time.monotonic', return_value=now):
            self.window._advance_state()
            self.root.after_cancel(self.window.state_job)
            self.window._show_current_frame()

    def test_explicit_work_entry_and_exit_have_distinct_finite_rituals(self):
        with patch('time.monotonic', return_value=10):
            self.window.work_var.set(True)
            self.window._toggle_work()
        self.assertEqual(self.window.companion.action.value, 'work_begin')
        self.tick(14)
        self.assertEqual(self.window.companion.action, Action.NONE)
        with patch('time.monotonic', return_value=15):
            self.window.work_var.set(False)
            self.window._toggle_work()
        self.assertEqual(self.window.companion.action.value, 'work_end')
        self.tick(20)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_quiet_mode_does_not_play_a_work_ritual(self):
        self.window.state = replace(self.window.state, quiet_mode=True)
        self.window.work_var.set(True)
        self.window._toggle_work()
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_settings_apply_keeps_the_opening_ritual_until_the_panel_closes(self):
        self.window._open_settings('companion')
        with patch('time.monotonic', return_value=10):
            self.window.work_var.set(True)
            self.window._toggle_work()
        self.tick(70)
        self.assertEqual(self.window.companion.action.value, 'work_begin')
        self.window.settings_window.close()
        self.tick(71)
        self.assertEqual(self.window.companion.action.value, 'work_begin')
        self.tick(74)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_short_manual_touch_returns_to_quiet_work_without_extra_action(self):
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.companion = release_head(touch_head(self.window.companion, 10), 10.2)
        self.tick(11.1)
        self.assertEqual(self.window.companion.action, Action.NONE)
        self.assertIsNone(self.window.fetch_game)
        self.assertIsNone(self.window.speech.text)
        self.tick(15.5)
        self.assertEqual(self.window.companion.action, Action.NONE)

    def test_touching_a_work_nap_wakes_before_returning_the_touch(self):
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.companion = begin(self.window.companion, Action.WORK_NAP, 10)
        with patch('time.monotonic', return_value=12):
            self.window._show_current_frame()
            self.window._on_press(self.event(96, 75))
        self.assertEqual(self.window.companion.action, Action.WAKE)
        self.assertEqual(self.window.companion.wake_into, Action.PET)

    def test_menu_during_work_nap_wake_finishes_the_displayed_stretch(self):
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.companion = begin(self.window.companion, Action.WORK_NAP, 10)
        with patch('time.monotonic', return_value=17.2):
            self.window._show_current_frame()
            clip, index = self.window.animator.dense_token
            self.assertEqual(clip, "work-nap-wake")
            self.window._hat_from_menu()
        self.assertEqual(self.window.companion.action, Action.HAT)
        self.assertEqual(self.window.animator.gesture_exit.segments, ((clip, index, 47),))

    def test_cup_wait_clicks_reply_instead_of_petting_or_feeding(self):
        for index, point in enumerate(((96, 75), (108, 139), (60, 145))):
            start = 10+index*20
            with patch('time.monotonic', return_value=start):
                self.window._start_cup_story()
            self.tick(start+3.7)
            self.assertEqual(self.window.companion.action, Action.CUP_WAIT)
            event = self.event(*point)
            with patch('time.monotonic', return_value=start+3.8):
                self.window._on_press(event)
                self.assertEqual(self.window.companion.action, Action.CUP_WAIT)
                self.window._on_release(event)
            self.assertEqual(self.window.companion.action, Action.WATER_THANKS)
            self.assertEqual(self.window.companion.feed_available_at, 0)
            self.tick(start+8)

    def test_work_rendering_uses_continuous_clips_not_static_sleep_poses(self):
        for action in ('work_begin', 'work_end', 'work_breathe', 'work_nap', 'work_stretch'):
            with self.subTest(action=action):
                frame = self.window.animator._dense_frame(action, .3)
                self.assertIsNotNone(frame)
                self.assertIsNotNone(frame.getbbox())
