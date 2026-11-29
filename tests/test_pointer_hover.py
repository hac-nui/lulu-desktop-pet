from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lulu_pet.ambient_motion import AmbientMotion
from lulu_pet.companion import Action, begin
from lulu_pet.movement import Point
from lulu_pet.pet_state import PetMood
import test_work_touch_preview as preview


class NearbyPointerTests(unittest.TestCase):
    def test_each_side_acquires_outside_the_canvas_in_normal_and_work(self):
        cases = ((-28, 60, -1, 0), (220, 60, 1, 0), (96, -28, 0, -1), (96, 236, 0, 1),
                 (-24, -24, -1, -1), (216, 232, 1, 1))
        for mode in ("normal", "work"):
            for x, y, dx, dy in cases:
                with self.subTest(mode=mode, point=(x, y)):
                    motion = AmbientMotion(0)
                    motion.look(0, 600, 600, mode, allowed=True, crown=False)
                    motion.look(0.005, x, y, mode, allowed=True, crown=False)
                    self.assertTrue(motion.hovering)
                    for sign, amount in zip((dx, dy), motion.eyes):
                        if sign:
                            self.assertGreater(sign * amount, 1.5)
                    self.assertLess(abs(motion.head_x) + abs(motion.head_y), 0.5)
                    for tick in range(1, 12):
                        motion.look(tick * 0.05, x, y, mode, allowed=True, crown=False)
                    for sign, amount in zip((dx, dy), (motion.head_x, motion.head_y)):
                        if sign:
                            self.assertGreater(sign * amount, 2.0)

    def test_exit_hysteresis_and_eye_head_settle_without_snapping(self):
        motion = AmbientMotion(0)
        motion.look(0.0, 240, 60, "work", allowed=True, crown=False)
        motion.look(0.05, 253, 60, "work", allowed=True, crown=False)
        self.assertTrue(motion.hovering)
        before = motion.eyes[0]
        motion.look(0.10, 262, 60, "work", allowed=True, crown=False)
        self.assertFalse(motion.hovering)
        self.assertGreater(motion.eyes[0], before * 0.5)
        self.assertLess(motion.eyes[0], before)
        for tick in range(3, 43):
            motion.look(tick * 0.05, 262, 60, "work", allowed=True, crown=False)
        self.assertFalse(motion.tracking)


class HoverPresentationTests(unittest.TestCase):
    setUp = preview.WorkTouchPreviewTests.setUp

    def sample(self, now, cursor):
        with patch("lulu_pet.pet_window.desktop_pointer", return_value=cursor) as read, \
             patch("time.monotonic", return_value=now):
            self.pet._advance_motion()
            self.pet.root.after_cancel(self.pet.motion_job)
            self.pet._show_current_frame()
        return read.call_count, self.pet.last_render_request

    def point(self, x, y):
        return Point(self.pet.label.winfo_rootx() + round(x * self.pet.render_scale),
                     self.pet.label.winfo_rooty() + round(y * self.pet.render_scale))

    def test_waiting_keeps_its_expression_and_layers_hover_at_negative_scaled_position(self):
        self.pet.state = replace(self.pet.state, work_mode=False, mood=PetMood.WAITING)
        self.pet._apply_desktop_options(140, "preview", True, False)
        self.pet.root.geometry("+-700+-400")
        self.pet.root.update()
        cursor = self.point(223, 64)
        self.assertLess(cursor.x, 0)
        self.assertGreater(cursor.x, self.pet.label.winfo_rootx() + self.pet.label.winfo_width())
        calls, request = self.sample(101.0, cursor)
        self.assertEqual(calls, 1)
        self.assertEqual(request[3], "expression-waiting")
        self.assertGreater(request[11][0], 1.5)
        self.assertIsNotNone(request[12])
        self.assertFalse(self.pet.animator.raw_dense)
        for tick in range(1, 40):
            calls, request = self.sample(101.0 + tick * 0.05, None)
        self.assertEqual(request[3], "expression-waiting")
        self.assertIsNone(request[11])
        self.assertIsNone(request[12])
        self.assertTrue(self.pet.animator.raw_dense)

    def test_press_drag_game_and_calm_options_take_priority_over_hover(self):
        cursor = self.point(-28, 60)
        _, request = self.sample(101.0, cursor)
        self.assertLess(request[11][0], -1.5)
        self.pet.drag_offset = (96, 75)
        calls, request = self.sample(101.05, cursor)
        self.assertEqual(calls, 0)
        self.assertIsNone(request[11])
        self.pet.drag_active = True
        _, request = self.sample(101.10, cursor)
        self.assertEqual(request[3], "lift")
        self.assertIsNone(request[11])
        self.pet.drag_offset = None
        self.pet.drag_active = False
        self.pet.companion = begin(self.pet.companion, Action.FEED, 101.15)
        _, request = self.sample(101.15, cursor)
        self.assertEqual(request[3], "feed")
        self.assertIsNone(request[11])
        self.pet.companion = begin(self.pet.companion, Action.NONE, 101.2)
        self.pet.rhythm_game = SimpleNamespace(pose=lambda now: ("rhythm-ready", 0, 0))
        _, request = self.sample(101.2, cursor)
        self.assertEqual(request[3], "rhythm-ready")
        self.assertIsNone(request[11])
        self.pet.rhythm_game = None
        for quiet, reduced in ((True, False), (False, True)):
            self.pet.state = replace(self.pet.state, quiet_mode=quiet)
            self.pet.preferences = replace(self.pet.preferences, behavior=replace(
                self.pet.preferences.behavior, reduced_motion=reduced))
            _, request = self.sample(101.25 + reduced * 0.05, cursor)
            self.assertIsNone(request[11])
            self.assertEqual((request[12].head_x, request[12].head_y), (0, 0))
