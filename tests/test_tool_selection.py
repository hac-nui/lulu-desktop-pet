import unittest
from dataclasses import replace
from unittest.mock import patch
from lulu_pet.companion import Action, BrushSession, begin
from lulu_pet.pet_state import PetMood
import test_work_touch_preview as fixture


class ToolSelectionTests(unittest.TestCase):
    setUp=fixture.WorkTouchPreviewTests.setUp
    event=fixture.WorkTouchPreviewTests.event
    paint=fixture.WorkTouchPreviewTests.paint
    act=fixture.WorkTouchPreviewTests.act

    def select(self,now):
        self.pet.brush_var.set(True)
        with patch('time.monotonic',return_value=now):
            self.pet._toggle_brush()

    def test_selecting_a_brush_waits_for_contact_in_both_modes(self):
        for work in (False,True):
            self.pet.state=replace(self.pet.state,work_mode=work)
            self.select(101)
            self.assertIsNotNone(self.pet.brush)
            for j in range(1,23):
                self.paint(101+j/30)
                self.assertEqual(self.pet.companion.action,Action.NONE)
                self.assertNotEqual(self.pet.state.mood,PetMood.HAPPY)
                self.assertNotIn(self.pet.animator.last_action,('brush','expression-happy'))
            self.act(102,self.pet._on_press,self.event(124,141))
            self.assertEqual(self.pet.companion.action,Action.BRUSH)
            self.act(102.01,self.pet._on_release,self.event(124,141))
            self.pet._stop_brush(102.02)

    def test_rapid_ear_taps_do_not_start_a_face_or_brush_action(self):
        for selected in (False, True):
            if selected:
                self.select(101)
            for side, (x, y) in ((-1, (59, 48)), (1, (134, 48))):
                for index in range(4):
                    now = 101.1 + index * .15
                    event = self.event(x, y)
                    handler = self.pet._on_press if index == 0 else self.pet._on_double_click
                    self.act(now, handler, event)
                    self.assertEqual(self.pet.ear_press, side)
                    self.act(now + .045, self.pet._on_release, event)
                    self.assertEqual(self.pet.ear_tap, (now + .045, side))
                    self.assertEqual(self.pet.companion.action, Action.NONE)
                    self.assertEqual(self.pet.companion.head_clicks, ())
                    self.assertIs(self.pet.brush_var.get(), selected)
            if selected:
                self.act(102, self.pet._on_press, self.event(124, 141))
                self.act(102.1, self.pet._on_drag, self.event(137, 141))
                self.assertEqual(self.pet.companion.action, Action.BRUSH)
                self.assertEqual(self.pet.brush.strokes, 1)

    def test_ear_press_still_lifts_after_crossing_the_head_drag_threshold(self):
        self.select(101)
        self.act(101.1, self.pet._on_press, self.event(59, 48))
        self.act(101.15, self.pet._on_drag, self.event(67, 48))
        self.assertFalse(self.pet.drag_active)
        event = self.event(83, 48)
        self.act(101.2, self.pet._on_drag, event)
        self.assertTrue(self.pet.drag_active)
        self.act(101.25, self.pet._on_release, event)
        self.assertIsNone(self.pet.ear_tap)
        self.assertFalse(self.pet.brush_var.get())

    def test_release_during_a_pending_stroke_does_not_replay_an_unseen_gesture(self):
        self.select(102)
        self.pet.companion=begin(self.pet.companion,Action.TICKLE,102)
        self.paint(102.45)
        self.act(102.46,self.pet._on_press,self.event(124,141))
        self.assertIsNotNone(self.pet.animator.gesture_exit)
        self.assertEqual(self.pet.animator.dense_token[0],'act-tickle')
        self.act(102.47,self.pet._on_drag,self.event(136,141))
        self.act(102.49,self.pet._on_release,self.event(136,141))
        self.assertEqual(self.pet.companion.action,Action.NONE)
        for tick in range(30):
            self.paint(102.50+tick/30)
            token=self.pet.animator.dense_token
            self.assertFalse(token and token[0]=='brush-exit')

    def test_stroke_samples_are_kept_without_painting_each_mouse_message(self):
        self.select(101)
        self.act(101.1,self.pet._on_press,self.event(124,141))
        with patch.object(self.pet,"_show_current_frame") as paint:
            for j,x in enumerate((131,137,129,118,128,138)):
                self.act(101.11+j/1000,self.pet._on_drag,self.event(x,141))
            self.assertGreaterEqual(self.pet.brush.strokes,3)
            paint.assert_not_called()
            with patch.object(self.pet,"_schedule_frame"):
                self.pet._advance_frame()
            paint.assert_called_once()

    def test_drag_from_brushing_presents_lift_from_frame_zero(self):
        self.select(101)
        self.act(101.0,self.pet._on_press,self.event(124,141))
        self.act(101.2,self.pet._on_drag,self.event(137,141))
        self.paint(101.8)
        self.act(101.81,self.pet._on_drag,self.event(181,115))
        self.assertTrue(self.pet.drag_active)
        timer=self.pet.animator.gesture_exit
        self.assertIsNotNone(timer)
        self.assertLessEqual(timer.duration, .2)
        self.paint(timer.end+.001)
        self.paint(timer.end+.04)
        self.assertEqual(self.pet.animator.dense_token,("lift-enter",0))
        self.paint(timer.end+.08)
        self.assertEqual(self.pet.animator.dense_token,("lift-enter",1))

    def test_brush_reversal_is_continuous_and_work_mode_gently_releases(self):
        for calm,amplitude in ((True,.29),(False,.72)):
            brush=BrushSession()
            brush.press(124,141)
            brush.head_offset(1.0,calm=calm)
            brush.move(140,141)
            before=brush.head_offset(1.20,calm=calm)
            brush.move(115,141)
            same=brush.head_offset(1.20,calm=calm)
            self.assertEqual(before,same)
            self.assertGreater(before,0)
            self.assertLessEqual(before,amplitude)
            after=brush.head_offset(1.20+1/30,calm=calm)
            self.assertLess(abs(after-before),amplitude)
            brush.release()
            released=brush.head_offset(1.20+1/30,calm=calm,settling=True)
            self.assertEqual(released,after)
            self.assertLess(abs(brush.head_offset(1.40,calm=calm,settling=True)),abs(after))
