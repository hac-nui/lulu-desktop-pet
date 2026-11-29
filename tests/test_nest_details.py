from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, sleep
from lulu_pet.interaction import HitZone, hit_zone
from lulu_pet.preferences import Preferences, load_preferences, save_preferences


class NestDetailsTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown
    event = desktop_tests.DesktopWindowV3Tests.event

    def test_color_changes_preserve_anchor_action_and_geometry(self):
        self.window._set_nest()
        anchor = self.window.nest_anchor
        geometry = self.window.nest_window.geometry
        before = self.window.companion
        pixels = set()
        for color in ("mint", "blue", "pink"):
            self.window._change_nest_color(color)
            pixels.add(self.window.nest_window.source.tobytes())
            self.assertEqual(self.window.nest_anchor, anchor)
            self.assertEqual(self.window.nest_window.geometry, geometry)
            self.assertEqual(self.window.companion, before)
        self.assertEqual(len(pixels), 3)

    def test_settle_doze_and_quiet_sleep_use_continuous_seated_clips(self):
        animator = self.window.animator
        for age, expected in ((0.4, "nest-enter"), (1.4, "nest-settle"), (5, "nest-loop"),
                              (30, "nest-doze"), (33, "nest-loop")):
            animator.render(("sleep", 3), 100+age, "sleep", age, nest=True)
            self.assertEqual(animator.dense_token[0], expected)
        for name in ("nest-settle", "nest-doze"):
            self.assertEqual(hit_zone(96, 163, 192, 208, (name, 15)), HitZone.POUCH)

    def test_wake_during_yawn_starts_at_visible_pose(self):
        self.window.nest_phase = "resting"
        self.window.companion = sleep(self.window.companion, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=102):
            self.window._show_current_frame()
        token = self.window.animator.dense_token
        with patch("lulu_pet.pet_window.time.monotonic", return_value=102.01):
            self.window._on_press(self.event(96, 103))
        self.assertEqual(self.window.companion.action, Action.WAKE)
        self.assertEqual(self.window.animator.dense_token, token)
        self.assertGreater(self.window.companion.started_at, 102.01)

    def test_feeding_keeps_the_blanket_until_it_lowers_then_wakes_before_feeding(self):
        self.window._set_nest()
        self.window.nest_phase = "resting"
        self.window.companion = sleep(self.window.companion, 100)
        nest = self.window.nest_window
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105):
            self.window._show_current_frame()
            self.window._on_bedside("cover")
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.4):
            self.window._on_bedside("knock")
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.54):
            before = nest.blink_frame(105.54)
            self.window._feed_from_menu()
        self.assertEqual(self.window.companion.action, Action.WAKE)
        self.assertEqual(self.window.companion.wake_into, Action.FEED)
        self.assertEqual(nest.blink_frame(105.54), before)
        self.assertFalse(nest.controls_visible)
        self.assertEqual(self.window.animator.dense_token[0], "nest-loop")
        self.assertIsNotNone(nest.covered_at)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.8):
            self.window._show_current_frame()
        self.assertIsNone(nest.covered_at)
        self.assertEqual(self.window.animator.dense_token[0], "nest-wake")

    def test_changing_a_covered_wake_request_does_not_replace_the_visible_wake(self):
        self.window._set_nest()
        self.window.nest_phase = "resting"
        self.window.companion = sleep(self.window.companion, 100)
        nest = self.window.nest_window
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105):
            self.window._show_current_frame()
            self.window._on_bedside("cover")
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.4):
            self.window._start_cup_story()
        original_wake_start = self.window.companion.started_at
        self.assertAlmostEqual(original_wake_start, 105.64)
        self.assertEqual(self.window.companion.wake_into, Action.CUP_ENTER)
        self.assertIsNotNone(nest.covered_at)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.5):
            self.window._hat_from_menu()
        self.assertEqual(self.window.companion.wake_into, Action.HAT)
        self.assertEqual(self.window.companion.started_at, original_wake_start)
        self.assertGreater(nest._blanket_level(105.5, instant=False), 0)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=105.7):
            self.window._show_current_frame()
        self.assertIsNone(nest.covered_at)
        self.assertEqual(self.window.animator.dense_token[0], "nest-wake")

    def test_bedside_peek_keeps_the_seated_silhouette_and_only_opens_one_eye(self):
        animator = self.window.animator
        seated = animator._ground_dense(animator.clips.frame("nest-loop", 0))
        peek = animator.nest_peek(seated, 7)
        self.assertEqual(peek.getchannel("A").tobytes(), seated.getchannel("A").tobytes())
        difference = ImageChops.difference(peek.convert("RGB"), seated.convert("RGB")).getbbox()
        self.assertIsNotNone(difference)
        self.assertGreaterEqual(difference[0], 105)
        self.assertGreaterEqual(difference[1], 89)
        self.assertLessEqual(difference[2], 131)
        self.assertLessEqual(difference[3], 107)

    def test_lowering_cloth_has_an_opaque_front_edge(self):
        self.window._set_nest()
        nest = self.window.nest_window
        nest.blanket = Image.new("RGBA", (104, 45), "#405060")
        actor = Image.new("RGBA", (192, 208), "#ffc040")
        nest.tap("cover", 100)
        nest.lower(100.5)
        intermediate = nest.composite_blanket(actor, 100.68)
        self.assertEqual(intermediate.getpixel((96, 185)), (64, 80, 96, 255))
        self.assertEqual(intermediate.getpixel((96, 169)), (255, 192, 64, 255))

    def test_color_round_trip_and_old_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"settings.json"
            path.write_text('{"version":3}')
            self.assertEqual(load_preferences(path).nest_color, "mint")
            value = replace(Preferences(), nest_color="pink")
            save_preferences(path, value)
            self.assertEqual(load_preferences(path), value)

    def test_quiet_sleep_does_not_autonomously_nod(self):
        animator = self.window.animator
        animator.render(("sleep", 3), 130, "sleep", 30, nest=True, calm=True)
        self.assertEqual(animator.dense_token[0], "nest-loop")

    def test_doze_frequency_changes_interval_not_animation_speed(self):
        animator = self.window.animator
        for period in (20, 45):
            age = 3.8 + period*0.55 + 0.5
            animator.render(("sleep", 3), 100+age, "sleep", age, nest=True, doze_period=period)
            self.assertEqual(animator.dense_token, ("nest-doze", 15))
        animator.render(("sleep", 3), 130, "sleep", 30, nest=True, doze_period=None)
        self.assertEqual(animator.dense_token[0], "nest-loop")

    def test_drag_takes_over_pending_yawn_exit_without_waiting(self):
        self.window.nest_phase = "resting"
        self.window.companion = sleep(self.window.companion, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=102):
            self.window._show_current_frame()
            self.window._on_press(self.event(96, 103))
        origin = self.root.winfo_x(), self.root.winfo_y()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=102.1):
            moved = self.event(160, 120)
            self.window._on_drag(moved)
        self.root.update_idletasks()
        self.assertTrue(self.window.drag_active)
        self.assertNotEqual((self.root.winfo_x(), self.root.winfo_y()), origin)
        self.assertFalse(self.window.animator.exit_segments)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=102.2):
            self.window._on_release(moved)
        self.assertIsNone(self.window.label.grab_current())

    def test_lift_from_seated_detail_reaches_the_lift_clip_within_a_third_of_a_second(self):
        animator = self.window.animator
        for age in (0.8 + 25 / 30, 30):
            with self.subTest(sleep_age=age):
                animator.render(("sleep", 3), 100, "sleep", 0, nest=True)
                animator.render(("sleep", 3), 100 + age, "sleep", age, nest=True)
                token = animator.dense_token
                self.assertIn(token[0], {"nest-settle", "nest-doze"})
                animator.render(("poke", 2), 130, "lift", 0)
                self.assertEqual(animator.dense_token, token)
                self.assertEqual(animator.lift_bridge, token)
                animator.render(("poke", 2), 130.34, "lift", .34)
                self.assertEqual(animator.dense_token[0], "lift-enter")
