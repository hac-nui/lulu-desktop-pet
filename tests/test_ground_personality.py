import unittest

from lulu_pet.displays import Rect
from lulu_pet.ground_game import GroundGame, GroundPhase
from lulu_pet.movement import Point


class GroundPersonalityTests(unittest.TestCase):
    def make(self):
        return GroundGame(Point(500, 300), Rect(0, 0, 1600, 1000), 0, mode="pass")

    def until(self, game, phase, start=0):
        for tick in range(round(start*120), round(game.deadline*120)):
            now = tick/120
            game.advance(now, game.origin)
            if game.phase == phase:
                return now
        self.fail(f"Missing {phase}: {game.phase}")

    def test_catch_acknowledges_user_before_next_push_with_ball_still(self):
        game = self.make()
        now = self.until(game, GroundPhase.WAIT)
        game.tap(now+0.1)
        now = self.until(game, GroundPhase.ACKNOWLEDGE, now+0.1)
        position, angle = game.ball_position, game.body.angle
        seen = []
        for tick in range(155):
            at = now + tick/120
            game.advance(at, game.origin)
            seen.append(game.presentation(at))
            self.assertEqual(game.ball_position, position)
            self.assertEqual(game.body.angle, angle)
        self.assertTrue(all(name == "ground-pass-right-ack" for name, _ in seen))
        self.assertGreater(len({age for _, age in seen}), 30)
        self.assertEqual(game.round_index, 1)
        self.assertIsNotNone(self.until(game, GroundPhase.PUSH, now+155/120))

    def test_wait_gaze_returns_to_user_and_tap_continues_current_look_pose(self):
        game = self.make()
        now = self.until(game, GroundPhase.WAIT)
        before = game.presentation(now+2.3)
        self.assertEqual(before[0], "ground-pass-right-wait")
        game.tap(now+2.3)
        self.assertEqual(game.presentation(now+2.3), before)
        self.assertEqual(game.phase, GroundPhase.BACK)

    def test_acknowledgment_can_pause_cancel_and_timeout_without_extra_ball(self):
        game = self.make()
        now = self.until(game, GroundPhase.WAIT)
        game.tap(now+0.1)
        now = self.until(game, GroundPhase.ACKNOWLEDGE, now+0.1)
        before = game.presentation(now+1)
        game.shift_clock(100)
        self.assertEqual(game.presentation(now+101), before)
        game.deadline = now+101
        game.advance(now+101, game.origin)
        self.assertEqual(game.phase, GroundPhase.RETIRE)
        self.assertEqual(game.presentation(now+101), before)
        self.assertEqual(len(game.space.bodies), 1)
        game.cancel()
        self.assertFalse(game.active)

    def test_rare_two_hand_steady_keeps_floor_rotation_and_returns_to_contact(self):
        for direction in (-1, 1):
            game = GroundGame(Point(500, 300), Rect(0, 0, 1600, 1000), 0,
                              mode="pass", preferred_direction=direction, steady=True)
            now = self.until(game, GroundPhase.WAIT)
            game.tap(now+0.1)
            now = self.until(game, GroundPhase.STEADY, now+0.1)
            start_x, angle = game.body.position.x, game.body.angle
            for tick in range(193):
                game.advance(now+tick/120, game.origin)
                self.assertAlmostEqual(game.body.position.y + game.radius, game.floor)
                self.assertAlmostEqual(game.body.angle-angle, (game.body.position.x-start_x)/game.radius)
            self.assertEqual(game.phase, GroundPhase.ACKNOWLEDGE)
            self.assertAlmostEqual(game.body.position.x, game.contact_x)
            now = self.until(game, GroundPhase.WAIT, now+1.6)
            game.tap(now+0.1)
            now = self.until(game, GroundPhase.ACKNOWLEDGE, now+0.1)
            self.assertEqual(game.round_index, 2)
            self.assertTrue(game.steady_used)
