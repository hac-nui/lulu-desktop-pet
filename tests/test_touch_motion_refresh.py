from dataclasses import replace
import unittest
from unittest.mock import patch

from lulu_pet.companion import Action
from lulu_pet.pet_state import PetMood
import test_work_touch_preview as fixture


class TouchMotionRefreshTests(unittest.TestCase):
    setUp = fixture.WorkTouchPreviewTests.setUp
    event = fixture.WorkTouchPreviewTests.event
    act = fixture.WorkTouchPreviewTests.act

    def show(self, now):
        with patch("time.monotonic", return_value=now):
            self.pet._show_current_frame()
        return self.pet.animator.dense_token

    def test_chest_press_drag_and_double_click_route_to_distinct_clips(self):
        self.pet.state = replace(self.pet.state, work_mode=False)
        press = self.event(106, 149)
        self.act(101, self.pet._on_press, press)
        self.assertEqual(self.pet.companion.action, Action.NONE)
        self.assertIsNone(self.show(101.1))
        self.act(101.15, self.pet._on_release, press)
        self.assertEqual(self.pet.companion.action, Action.NONE)
        self.assertFalse(self.pet._commit_body_tap(101.49))
        self.assertTrue(self.pet._commit_body_tap(101.5))
        self.assertEqual(self.pet.companion.action, Action.BODY_TAP)
        self.assertEqual(self.show(101.5)[0], "act-body_tap")
        self.act(102, self.pet._on_press, press)
        drag = self.event(139, 168)
        self.act(102.1, self.pet._on_drag, drag)
        self.assertTrue(self.pet.drag_active)
        self.assertNotEqual(self.pet.companion.action, Action.BODY_TAP)
        self.act(102.2, self.pet._on_release, drag)
        self.act(103, self.pet._on_double_click, self.event(106, 149))
        self.assertEqual(self.show(103.3)[0], "act-tickle")

    def test_second_press_consumes_the_pending_body_tap(self):
        self.pet.state = replace(self.pet.state, work_mode=False)
        press = self.event(106, 149)
        self.act(101, self.pet._on_press, press)
        self.act(101.05, self.pet._on_release, press)
        self.assertIsNone(self.show(101.44))
        self.act(101.45, self.pet._on_double_click, press)
        self.act(101.49, self.pet._on_release, press)
        self.assertEqual(self.show(101.51)[0], "act-tickle")
        self.assertFalse(self.pet._commit_body_tap(101.6))
        self.assertIsNone(self.pet.animator.gesture_exit)

    def test_first_body_drag_reaches_the_lift_without_playing_a_tap_tail(self):
        self.pet.state = replace(self.pet.state, work_mode=False)
        press = self.event(106, 149)
        self.act(101, self.pet._on_press, press)
        self.assertIsNone(self.show(101.12))
        drag = self.event(106, 113)
        self.act(101.13, self.pet._on_drag, drag)
        self.assertTrue(self.pet.drag_active)
        self.assertEqual(self.pet.animator.dense_token, ("lift-enter", 0))
        self.assertIsNone(self.pet.animator.gesture_exit)
        self.assertEqual(self.pet.motion.y, drag.y_root - self.pet.drag_offset[1])

    def test_each_idle_expression_enters_then_loops_and_task_changes_restart(self):
        for i, mood in enumerate((PetMood.WAITING, PetMood.CRYING, PetMood.ANGRY, PetMood.HAPPY,
                                  PetMood.THINKING, PetMood.TALKING, PetMood.FAILED)):
            now = 101 + i
            self.pet.state = replace(self.pet.state, mood=mood, last_interaction_at=now)
            previous=self.pet.animator.dense_token
            token=self.show(now)
            if i==0:self.assertEqual(token,("notice-"+mood.value,0))
            else:self.assertTrue(token==previous or token[0].startswith("join-"),token)
            self.assertEqual(self.show(now + .5)[0], "expression-" + mood.value)
        self.pet.state = replace(self.pet.state, mood=PetMood.IDLE)
        with patch.object(self.pet, "_task_pose", return_value=("talking", 2)):
            self.assertNotEqual(self.show(110), ("notice-talking", 0))
            self.assertEqual(self.show(110.5)[0], "expression-talking")

    def test_sparse_action_routes_have_an_authored_phrase(self):
        animator = self.pet.animator
        for name in ("full", "hat", "protect", "cap_guard", "bag", "tickle", "nuzzle", "belly_guard",
                     "peek", "nod", "hat_tilt", "bag_search", "wrong_item", "stow", "invite_play", "greet"):
            frame = animator._dense_frame(name, .25)
            self.assertEqual(frame.info["lulu_frame"][0], "act-" + name)
