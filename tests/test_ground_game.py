import math
import unittest

from lulu_pet.displays import Rect
from lulu_pet.movement import Point
from lulu_pet.ground_game import GroundGame, GroundPhase


class GroundGameTests(unittest.TestCase):
    def game(self, mode="roll", scale=1, origin=Point(500, 300), area=Rect(0, 0, 1600, 1000)):
        return GroundGame(origin, area, 0, scale=scale, mode=mode)

    def drive(self, game, until, start=0, limit=50):
        for tick in range(round(start * 120), round(limit * 120)):
            now = tick / 120
            game.advance(now, game.target if game.moving else game.last_pet)
            if game.phase == until:
                return now
        self.fail(f"Missing {until}: {game.phase}")

    def test_hand_contact_precedes_first_ball_motion_and_rotation_matches_distance(self):
        for direction in (-1, 1):
            game = self.game()
            game = GroundGame(game.origin, game.area, 0, preferred_direction=direction)
            initial = game.ball_position
            for tick in range(193):
                game.advance(tick / 120, game.origin)
                if game.contact_at is None:
                    self.assertEqual(game.ball_position, initial)
            self.assertIsNotNone(game.contact_at)
            self.assertNotEqual(game.ball_position, initial)
            before_x, angle = game.body.position.x, game.body.angle
            game.advance(1.7, game.origin)
            self.assertAlmostEqual(game.body.angle - angle, (game.body.position.x - before_x) / game.radius, places=6)

    def test_ground_baseline_bounds_and_natural_slowdown_at_all_sizes_and_edges(self):
        for scale in (0.6, 1, 1.4, 2.1):
            for area in (Rect(0, 0, 1600, 1000), Rect(-1600, -200, 1600, 1000)):
                for side in (0, 1):
                    origin = Point(area.x + (area.width - round(192 * scale) if side else 0), area.y + 250)
                    game = self.game(scale=scale, origin=origin, area=area)
                    last_speed = None
                    phases = set()
                    for tick in range(1800):
                        game.advance(tick / 120, game.target if game.moving else game.last_pet)
                        phases.add(game.phase)
                        self.assertAlmostEqual(game.body.position.y + game.radius, game.floor, places=5)
                        self.assertGreaterEqual(game.ball_position.x, area.x + round(24 * scale) - 1)
                        self.assertLessEqual(game.ball_position.x, area.right - round(24 * scale) + 1)
                        if game.phase in {GroundPhase.ROLL, GroundPhase.FOLLOW}:
                            speed = abs(game.body.velocity.x)
                            if last_speed is not None:
                                self.assertLessEqual(speed, last_speed + 1e-6)
                            last_speed = speed
                        if not game.active:
                            break
                    self.assertTrue({GroundPhase.LOOK, GroundPhase.REACH, GroundPhase.PUSH,
                                     GroundPhase.FOLLOW, GroundPhase.WATCH, GroundPhase.RETIRE} <= phases)
                    self.assertFalse(game.active)
                    self.assertTrue(game.success)

    def test_pass_clicks_return_one_ball_and_repeated_clicks_do_not_reset(self):
        game = self.game("pass")
        now = self.drive(game, GroundPhase.WAIT)
        body = game.body
        self.assertFalse(game.delivered)
        game.tap(now + 0.1)
        self.assertEqual(game.phase, GroundPhase.BACK)
        clock = game.phase_at
        game.tap(now + 0.2)
        self.assertEqual(game.phase_at, clock)
        now = self.drive(game, GroundPhase.CATCH, now + 0.1)
        now = self.drive(game, GroundPhase.WAIT, now + 0.01)
        self.assertEqual(game.round_index, 1)
        self.assertIs(game.body, body)
        self.assertEqual(len(game.space.bodies), 1)
        game.cancel()
        self.assertFalse(game.active)

    def test_no_response_times_out_and_pause_preserves_all_deadlines(self):
        game = self.game("pass")
        now = self.drive(game, GroundPhase.WAIT)
        original = game.ball_position
        deadline = game.deadline
        game.shift_clock(100)
        self.assertEqual(game.deadline, deadline + 100)
        game.advance(now + 100.2, game.origin)
        self.assertEqual(game.ball_position, original)
        self.assertEqual(game.phase, GroundPhase.WAIT)
        game.advance(now + 109, game.origin)
        self.assertEqual(game.phase, GroundPhase.RETIRE)
        game.advance(now + 110, game.origin)
        self.assertFalse(game.active)
        self.assertFalse(game.success)
