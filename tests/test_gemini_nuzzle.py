import unittest

from lulu_pet.companion import Action
from lulu_pet.motion_feel import LiveTouch
import test_work_touch_preview as preview


class GeminiNuzzleTests(unittest.TestCase):
    setUp = preview.WorkTouchPreviewTests.setUp
    act = preview.WorkTouchPreviewTests.act
    event = preview.WorkTouchPreviewTests.event
    paint = preview.WorkTouchPreviewTests.paint
    pixels = preview.WorkTouchPreviewTests.pixels

    def stroke(self, enabled=True, direction=1):
        pet=self.pet
        pet.gemini_var.set(enabled)
        self.act(101,pet._on_press,self.event())
        self.act(101.25,pet._on_drag,self.event(96-11*direction))
        self.act(101.53,pet._on_drag,self.event(96+11*direction))
        for tick in range(17,31):
            self.paint(101+tick/30)
        held=self.pixels()
        self.act(102,pet._on_release,self.event(96+11*direction))
        self.assertEqual(held,self.pixels())
        self.assertEqual(pet.companion.action,Action.WORK_CUDDLE)
        self.paint(102.55)

    def test_real_film_can_be_regripped_without_restarting_at_frame_zero(self):
        self.stroke()
        pose=self.pet.live_touch.pose
        self.assertGreater(pose.film_frame,10)
        self.assertEqual(pose.film_weight,1)
        self.act(102.55,self.pet._on_press,self.event(102))
        self.assertEqual(self.pet.live_touch.pose.film_frame,pose.film_frame)
        self.act(102.57,self.pet._on_drag,self.event(145,87))
        self.assertTrue(self.pet.drag_active)
        self.assertEqual(self.pet.live_touch.pose.film_frame,pose.film_frame)
        self.paint(102.57+LiveTouch.LIFT_BLEND+.04)
        self.assertEqual(self.pet.live_touch.pose.film_weight,0)
        self.assertEqual(self.pet.animator.last_action,"lift")

    def test_classic_choice_uses_existing_rightward_motion(self):
        self.stroke(enabled=False)
        self.assertEqual(self.pet.live_touch.pose.film_weight,0)
        self.assertGreater(self.pet.live_touch.pose.x,0)

    def test_leftward_touch_keeps_its_grok_profile(self):
        self.stroke(direction=-1)
        self.assertEqual(self.pet.live_touch.pose.film_weight,0)
        self.assertLess(self.pet.live_touch.pose.x,0)
