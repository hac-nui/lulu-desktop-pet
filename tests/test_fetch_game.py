import unittest

from lulu_pet.displays import Rect
from lulu_pet.fetch_game import Bounds, FetchGame, FetchPhase, PICKUP_BRAKE_SECONDS
from lulu_pet.movement import Point


class FetchGameTests(unittest.TestCase):
    def make_game(self):
        return FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0.0)

    def test_offer_drag_throw_pickup_return_and_deliver(self):
        game = self.make_game()
        game.advance(1.4, Point(500, 300))
        self.assertEqual(game.phase, FetchPhase.READY)
        game.grab(1.5, Point(620, 420))
        game.drag(1.7, Point(800, 300))
        game.release(1.8, Point(850, 290))
        self.assertEqual(game.phase, FetchPhase.FLIGHT)
        for tick in range(120):
            game.advance(1.8 + tick / 30, Point(500, 300))
            if game.phase == FetchPhase.CHASE:
                break
        self.assertEqual(game.phase, FetchPhase.CHASE)
        game.advance(6.0, game.target)
        self.assertEqual(game.phase, FetchPhase.PICKUP)
        game.advance(7.0, game.target)
        self.assertEqual(game.phase, FetchPhase.CARRY)
        game.advance(8.0, game.origin)
        self.assertEqual(game.phase, FetchPhase.DELIVER)
        self.assertTrue(game.delivered)
        game.accept(8.2)
        self.assertFalse(game.active)
        self.assertTrue(game.success)

    def test_ball_uses_fixed_physics_steps_and_stays_in_play_area(self):
        game = self.make_game()
        game.advance(1.4, game.origin)
        game.grab(1.5, Point(620, 420))
        game.drag(1.6, Point(-10000, -10000))
        self.assertTrue(game.bounds.contains(game.ball_position, game.radius))
        game.release(1.7, Point(10000, -10000))
        for tick in range(300):
            game.advance(1.7 + tick / 120, game.origin)
            self.assertTrue(game.bounds.contains(game.ball_position, game.radius, tolerance=2))
        self.assertGreater(game.physics_steps, 100)

    def test_filmed_pickup_waits_for_a_complete_brake_at_the_ball(self):
        area = Rect(0, 0, 1100, 640)
        game = FetchGame(Point(420, 310), Bounds.for_work_area(area, 1), 0,
                         pet_area=area, recovery={"pickup": [(96, 169)]})
        game.body.position = (440, game.bounds.bottom - game.radius)
        game.phase = FetchPhase.CHASE
        game.advance(1, game.target)
        self.assertEqual(game.phase, FetchPhase.CHASE)
        self.assertEqual(game.settled_at, 1)

        game.advance(1.05, game.origin)
        self.assertIsNone(game.settled_at)
        game.advance(1.1, game.target)
        game.advance(1.1 + PICKUP_BRAKE_SECONDS - .01, game.target)
        self.assertEqual(game.phase, FetchPhase.CHASE)
        game.advance(1.1 + PICKUP_BRAKE_SECONDS + .01, game.target)
        self.assertIn(game.phase, {FetchPhase.EDGE_ROLL, FetchPhase.PICKUP})

    def test_tap_throws_a_short_arc_and_cancellation_is_idempotent(self):
        game = self.make_game()
        game.advance(1.4, game.origin)
        game.grab(1.5, game.ball_position)
        game.release(1.6, game.ball_position)
        self.assertGreater(game.speed, 0)
        game.cancel()
        game.cancel()
        self.assertFalse(game.active)
        self.assertFalse(game.success)

    def test_pausing_moves_deadlines_without_moving_ball(self):
        game = self.make_game()
        game.advance(1.4, game.origin)
        before = game.ball_position
        game.shift_clock(100)
        game.advance(101.5, game.origin)
        self.assertTrue(game.active)
        self.assertEqual(game.ball_position, before)

    def test_abandoned_round_has_a_finite_timeout(self):
        game = self.make_game()
        game.advance(60, game.origin)
        self.assertFalse(game.active)
        self.assertFalse(game.success)
