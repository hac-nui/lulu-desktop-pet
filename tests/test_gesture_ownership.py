from dataclasses import replace
import unittest
from unittest.mock import patch

from lulu_pet.companion import Action, begin
from lulu_pet.gesture_exit import gesture_exit
import test_work_touch_preview as fixture


class GestureOwnershipTests(unittest.TestCase):
    setUp=fixture.WorkTouchPreviewTests.setUp
    paint=fixture.WorkTouchPreviewTests.paint
    act=fixture.WorkTouchPreviewTests.act

    def brush_exit_at(self,now):
        self.pet.state=replace(self.pet.state,work_mode=False)
        self.pet.companion=begin(self.pet.companion,Action.BRUSH,now-1)
        self.paint(now)
        self.pet.companion=begin(self.pet.companion,Action.BRUSH_EXIT,now)
        self.paint(now+.28)
        self.assertEqual(self.pet.animator.dense_token[0],"brush-exit")

    def assert_neutral_brush_endpoint(self):
        animator = self.pet.animator
        self.assertEqual(animator.dense_token, ("pet-enter", 0))
        self.assertEqual(self.pet.last_actor_pose.convert("RGBa").tobytes(),
                         animator.images["idle", 0].convert("RGBa").tobytes())

    def test_menu_request_keeps_one_pose_owner_and_shows_endpoint(self):
        self.brush_exit_at(101)
        token=self.pet.animator.dense_token
        self.act(101.28,self.pet._play_from_menu,Action.TICKLE)
        self.assertEqual(self.pet.animator.dense_token,token)
        end=self.pet.animator.gesture_exit.end
        self.assertEqual(self.pet.companion.started_at,end)
        self.paint(end+.01)
        self.assert_neutral_brush_endpoint()
        self.paint(end+.045)
        self.assertEqual(self.pet.animator.dense_token,("act-tickle",0))

    def test_queued_game_waits_for_visible_brush_endpoint(self):
        self.brush_exit_at(101)
        self.act(101.28,self.pet._start_fetch,"basket")
        self.assertTrue(self.pet.pending_fetch)
        self.assertIsNone(self.pet.fetch_game)
        end=self.pet.animator.gesture_exit.end
        self.paint(end+.02)
        self.assert_neutral_brush_endpoint()
        self.paint(end+.06)
        self.paint(end+.1)
        self.assertIsNotNone(self.pet.fetch_game)
        self.assertIsNotNone(self.pet.basket_game)

    def test_short_release_only_lowers_the_partially_raised_pose(self):
        actor=self.pet.animator
        start=actor._dense_frame("brush",4/30)
        actor.dense_token=start.info["lulu_frame"]
        duration=actor.brush_release_duration(actor.dense_token)
        self.assertLess(duration,.2)
        frames=[actor._dense_frame("brush-exit",n/30).info["lulu_frame"] for n in range(6)]
        self.assertEqual(frames,[("pet-enter",i) for i in (4,3,2,1,0,0)])

    def test_rebrush_before_the_wrist_settles_resumes_from_its_visible_frame(self):
        actor = self.pet.animator
        actor.last_action = "brush-exit"
        actor.dense_token = ("brush-exit", 6)
        self.assertIsNone(actor.finish_reaction_before("brush", 101, None))
        resumed = [actor._dense_frame("brush", step / 30).info["lulu_frame"] for step in range(8)]
        self.assertEqual(resumed, [("brush-exit", i) for i in range(6, -1, -1)] + [("brush", 9)])

        actor.dense_token = resumed[2]
        self.assertAlmostEqual(actor.brush_release_duration(actor.dense_token), 41 / 30)
        released = [actor._dense_frame("brush-exit", step / 30).info["lulu_frame"] for step in range(41)]
        self.assertEqual(released, [("brush-exit", i) for i in range(4, 45)])

    def test_rebrush_near_the_end_finishes_only_the_remaining_settle_frames(self):
        actor = self.pet.animator
        actor.last_action = "brush-exit"
        actor.dense_token = ("brush-exit", 42)
        resumed = [actor._dense_frame("brush", step / 30).info["lulu_frame"] for step in range(5)]
        self.assertEqual(resumed, [("brush-exit", 42), ("brush-exit", 43), ("brush-exit", 44),
                                   ("pet-enter", 0), ("pet-enter", 1)])

    def test_mid_balance_and_body_tap_can_finish_at_a_single_neutral_endpoint(self):
        lib=self.pet.animator.clips
        for name,action in (("balance","balance"),("act-body_tap","body_tap")):
            choice=gesture_exit(lib,action,(name,lib.count(name)//2),"tickle",3,None)
            self.assertIsNotNone(choice)
            self.assertEqual(choice.frame(lib,3)[1],(name,lib.count(name)//2))
            self.assertIn(choice.frame(lib,choice.end+.01)[1],((name,0),(name,lib.count(name)-1)))
        self.assertIsNone(gesture_exit(lib,"bag_search",("act-bag_search",10),"wrong_item",3,None))

    def test_belly_peek_uses_guard_endpoint_and_can_relax_when_interrupted(self):
        library = self.pet.animator.clips
        library.specs.setdefault("act-belly_peek", {"frames": 27})
        guarded = ("act-belly_guard", 25)
        self.assertIsNone(gesture_exit(library, "belly_guard", guarded, "belly_peek", 4, None))
        lower_guard = gesture_exit(library, "belly_guard", guarded, "pet", 4, None)
        self.assertEqual(lower_guard.segments, (("act-belly_guard", 25, 0),))
        lower_peek = gesture_exit(library, "belly_peek", ("act-belly_peek", 5), "pet", 5, None)
        self.assertEqual(lower_peek.segments, (("act-belly_peek", 5, 26),))
