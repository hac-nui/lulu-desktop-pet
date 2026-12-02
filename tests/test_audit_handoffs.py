"""Regress the visible handoffs that were missed by the R3 suite."""
from pathlib import Path
import unittest

from lulu_pet.ambient_motion import AmbientMotion
from lulu_pet.animation import SpriteAnimator
from lulu_pet.gesture_exit import gesture_exit
from lulu_pet.minigames import RhythmGame
from lulu_pet.motion_feel import LiveTouchPose


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class AuditHandoffsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = {p.name: images for p in ASSETS.iterdir()
                     if p.is_dir() and (images := sorted(p.glob("frame_*.png")))}

    def animator(self):
        return SpriteAnimator(self.paths, 100)

    def test_contact_releases_palm_before_incoming_menu_pose(self):
        actor = self.animator()
        shown = actor.render(("highfive", 2), 100, "contact", 7 / 30)
        until = actor.finish_reaction_before("hat", 100.01, shown)
        self.assertGreater(until, 100.01)
        self.assertIs(actor.render(("idle", 0), 100.01, "hat"), shown)
        self.assertEqual(actor.gesture_exit.segments, (("contact", 7, 32),))

    def test_landed_body_tap_can_only_finish_forward(self):
        actor = self.animator()
        for index in (12, 14, 19, 21):
            token = ("act-body_tap", index)
            transition = gesture_exit(actor.clips, "body_tap", token, "tickle", 100, None)
            self.assertEqual(transition.segments, (("act-body_tap", index, 44),))

    def test_hires_gesture_exit_keeps_already_displayed_frame_token(self):
        actor = self.animator()
        shown = actor.render(("idle", 0), 100, "hat", 12 / 30)
        self.assertTrue(actor.raw_dense)
        token = actor.dense_token
        actor.finish_reaction_before("tickle", 100.02, shown)
        actor.render(("idle", 0), 100.02, "tickle")
        self.assertEqual(actor.dense_token, token)
        self.assertTrue(actor.raw_dense)

    def test_nuzzle_exit_uses_visible_film_strength(self):
        actor = self.animator()
        shown = actor.render(("idle", 0), 100, "work_cuddle", .5,
                             touch_pose=LiveTouchPose(.9, 0, 0, 12, 1))
        self.assertEqual(actor.live_film_token, ("gemini-nuzzle", 51))
        actor.finish_reaction_before("hat", 100.02, shown)
        self.assertEqual(actor.gesture_exit.segments[:4],
                         tuple(("gemini-nuzzle", i, i) for i in (51, 50, 49, 48)))

    def test_invite_fruit_and_bare_handoff_cannot_share_a_render_key(self):
        actor = self.animator()
        with_orange = actor.render(("idle", 0), 100, "invite_play", 2, prop=0)
        bare = actor.render(("idle", 0), 100.01, "invite_play", 2)
        self.assertEqual(with_orange.info["lulu_render"], ("act-invite_play", 60, "orange"))
        self.assertNotEqual(bare.info.get("lulu_render"), with_orange.info["lulu_render"])
        self.assertNotEqual(bare.tobytes(), with_orange.tobytes())

    def test_reduced_brush_presents_and_releases_a_real_pose(self):
        actor = self.animator()
        actor.render(("idle", 0), 100, "brush", 0, reduced=True)
        actor.render(("idle", 0), 100.5, "brush", .5, reduced=True)
        self.assertEqual(actor.dense_token, ("pet-enter", 12))
        actor.render(("idle", 0), 100.6, "brush-exit", .15, reduced=True)
        self.assertEqual(actor.dense_token[0], "pet-enter")
        self.assertLess(actor.dense_token[1], 12)

    def test_reduced_land_is_reversible_even_without_a_setdown_object(self):
        actor = self.animator()
        actor.last_action = "land"
        actor.dense_token = ("land", 4)
        actor.begin_regrip()
        self.assertEqual((actor.regrip.clip, actor.regrip.first, actor.regrip.last), ("land", 4, 0))

    def test_empty_render_tick_does_not_restart_the_right_turn(self):
        ambient = AmbientMotion(100)
        ambient.sample(100, (100, 100), 1.965, "work", walking=True, looking=False)
        moving = ambient.sample(100.025, (107, 100), 1.965, "work", walking=True, looking=False)
        empty = ambient.sample(100.040, (107, 100), 1.965, "work", walking=True, looking=False)
        self.assertGreater(moving.facing, 0)
        self.assertEqual((empty.facing, empty.step_phase), (moving.facing, moving.step_phase))
        stopped = ambient.sample(100.2, (107, 100), 1.965, "work", walking=True, looking=False)
        self.assertLess(stopped.facing, moving.facing)

    def test_rhythm_demo_crosses_real_raise_and_lower_clips(self):
        game = RhythmGame(100)
        raise_pose, raised, lower = (game.pose(100 + t) for t in (.33, .58, .71))
        self.assertEqual(raise_pose[0], "rhythm-highfive")
        self.assertGreater(raise_pose[1], 0)
        self.assertLess(raise_pose[1], raised[1])
        self.assertGreater(lower[1], 4.4)
        self.assertEqual(game.pose(100.94)[0], "none")

    def test_recovery_delivery_uses_its_own_held_and_neutral_anchors(self):
        actor = self.animator()
        offered = actor.clips.frame("recovery-offer", 29 / 30)
        actor.dense_token = offered.info["lulu_frame"]
        actor.finish_ground(100)
        first = actor._exit_frame(100)
        self.assertEqual(first.convert("RGBa").tobytes(), offered.convert("RGBa").tobytes())
        end = actor._exit_frame(actor.exit_finishes_at)
        last = actor.clips.count("recovery-game-release") - 1
        self.assertEqual(end.info["lulu_frame"], ("recovery-game-release", last))
        transition = gesture_exit(actor.clips, "recovery-ready", offered.info["lulu_frame"], "pet", 102, offered)
        self.assertEqual(transition.segments[-1], ("recovery-game-release", 0, last))
