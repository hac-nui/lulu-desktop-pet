import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action


class CrownClickFeedbackTests(unittest.TestCase):
    setUp=desktop_tests.DesktopWindowV3Tests.setUp
    tearDown=desktop_tests.DesktopWindowV3Tests.tearDown
    event=desktop_tests.DesktopWindowV3Tests.event

    def tap_visible_fruit(self, now):
        pet=self.window
        with patch('time.monotonic',return_value=now):
            pet._show_current_frame()
            hit=pet.animator.clips.hit_targets(pet.animator.dense_token)
            x,y=(hit.hat_x,hit.hat_y) if hit else (96,32)
            event=self.event(x,y)
            pet._on_press(event)
            pet._on_release(event)

    def test_second_tap_on_settling_fruit_does_not_queue_a_happy_wave(self):
        pet=self.window
        self.tap_visible_fruit(100)
        self.assertEqual(pet.companion.action,Action.CAP_GUARD)
        start=pet.companion.started_at
        self.tap_visible_fruit(100.93)
        self.assertEqual(pet.companion.started_at,start)
        with patch('time.monotonic',return_value=101.34):
            pet._advance_state()
            pet.root.after_cancel(pet.state_job)
            pet._show_current_frame()
        self.assertEqual(pet.companion.action,Action.NONE)
        self.assertNotIn((pet.animator.dense_token or ('',0))[0],('notice-happy','expression-happy'))

    def test_crown_tap_during_a_meal_preserves_the_bite_and_cooldown(self):
        pet=self.window
        with patch('time.monotonic',return_value=100):
            pouch=self.event(60,145)
            pet._on_press(pouch)
            pet._on_release(pouch)
        before=pet.companion
        self.assertEqual(before.action,Action.FEED)
        self.tap_visible_fruit(102)
        self.assertEqual(pet.companion.action,Action.FEED)
        self.assertEqual(pet.companion.started_at,before.started_at)
        self.assertEqual(pet.companion.feed_available_at,before.feed_available_at)

    def test_double_click_binding_does_not_append_a_wave(self):
        pet=self.window
        self.tap_visible_fruit(100)
        with patch('time.monotonic',return_value=100.20):
            event=self.event(96,32)
            pet._on_double_click(event)
            pet._on_release(event)
        self.assertEqual(pet.companion.action,Action.CAP_GUARD)
        self.assertLessEqual(pet.happy_until,100.20)
