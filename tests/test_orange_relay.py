import unittest

from lulu_pet.fetch_game import Bounds, FetchGame, FetchPhase
from lulu_pet.displays import Rect
from lulu_pet.movement import Motion, Point


class OrangeRelayTests(unittest.TestCase):
    def delivered(self):
        game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0)
        game.delivered = True
        game.last_pet = game.origin
        game._enter(FetchPhase.DELIVER, 8)
        game.last_at = 8
        return game

    def test_clicking_delivery_accepts_but_dragging_starts_a_new_round_without_a_menu(self):
        game = self.delivered()
        point = game.ball_position
        game.grab(8.1, point)
        self.assertEqual(game.phase, FetchPhase.DRAGGING)
        game.release(8.2, point)
        self.assertEqual(game.phase, FetchPhase.DONE)
        self.assertTrue(game.success)
        game = self.delivered()
        origin = game.origin
        point = game.ball_position
        game.grab(8.1, point)
        moved = Point(point.x + 100, point.y - 40)
        game.drag(8.2, moved)
        game.release(8.3, moved)
        self.assertEqual(game.phase, FetchPhase.FLIGHT)
        self.assertEqual(game.round_index, 1)
        self.assertFalse(game.delivered)
        self.assertFalse(game.success)
        self.assertEqual(game.origin, origin)
        self.assertAlmostEqual(game.deadline, 32.1)

    def test_relay_hold_pause_and_timeout_remain_finite(self):
        game = self.delivered()
        game.grab(8.1, game.ball_position)
        before = game.deadline
        game.shift_clock(100)
        self.assertEqual(game.deadline, before + 100)
        game.advance(game.deadline + 1, game.origin)
        self.assertFalse(game.active)
        self.assertEqual(game.round_index, 0)
        self.assertTrue(game.success, "Already delivered round remains successful; no new round was awarded")

    def test_player_roll_stops_on_the_floor_then_is_picked_up_and_carried_home(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0,
                                 mode="roll", roll_direction=direction)
                point = game.ball_position
                game.grab(0.1, point)
                moved = Point(point.x + 100 * direction, point.y - 100)
                game.drag(0.2, Point(point.x + 55 * direction, point.y - 60))
                game.release(0.3, moved)
                self.assertEqual(game.body.velocity.y, 0)
                self.assertGreater(game.body.velocity.x * direction, 0, "A roll must follow the drag direction")
                self.assertLessEqual(abs(game.body.velocity.x), 340)
                self.assertLessEqual(abs(game.ball_position.y - game.roll_y), 2)
                motion = Motion(500, 300)
                phases = []
                previous_ball = game.ball_position
                planting = []
                for tick in range(700):
                    now = 0.3 + tick / 30
                    pet = Point(round(motion.x), round(motion.y))
                    game.advance(now, pet)
                    if not phases or phases[-1] != game.phase:
                        phases.append(game.phase)
                    if game.phase in {FetchPhase.FLIGHT, FetchPhase.CHASE}:
                        self.assertEqual(game.ball_position.y, game.roll_y)
                        self.assertGreaterEqual((game.ball_position.x - previous_ball.x) * direction, 0)
                        previous_ball = game.ball_position
                        if game.settled_at is not None:
                            planting.append(pet)
                    elif game.phase == FetchPhase.PICKUP:
                        self.assertEqual(game.pickup_start, previous_ball)
                        self.assertEqual(pet, game.target)
                        self.assertLessEqual(abs(pet.x + 96 - previous_ball.x), 1)
                        if now - game.phase_at < .3:
                            self.assertEqual(game.ball_position, previous_ball)
                    elif game.phase == FetchPhase.CARRY:
                        self.assertFalse(game.delivered)
                        self.assertEqual(game.ball_position.x, pet.x + 96)
                    if game.phase in {FetchPhase.CHASE, FetchPhase.CARRY}:
                        motion = game.move_pet(motion, 1 / 30)
                    self.assertTrue(game.bounds.contains(game.ball_position, game.radius, tolerance=2))
                    if game.delivered:
                        break
                self.assertEqual(phases, [FetchPhase.FLIGHT, FetchPhase.CHASE, FetchPhase.PICKUP,
                                          FetchPhase.CARRY, FetchPhase.DELIVER])
                self.assertGreaterEqual(len(planting), 3)
                self.assertEqual(len(set(planting)), 1)
                self.assertGreater((planting[0].x - game.origin.x) * direction, 100)
                self.assertTrue(game.delivered)
                self.assertEqual(pet, game.origin)
                self.assertEqual(Point(round(game.body.position.x), round(game.body.position.y)), previous_ball)

    def test_unknown_roll_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0, mode="unknown")

    def test_roll_ground_matches_the_sprite_foot_baseline(self):
        game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0, mode="roll")
        self.assertEqual(game.roll_y + game.radius, 487)

    def test_tapping_a_ground_orange_is_a_gentle_push(self):
        game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0, mode="roll")
        point = game.ball_position
        game.grab(0.1, point)
        game.release(0.2, point)
        self.assertLessEqual(abs(game.body.velocity.x), 140)

    def test_relay_does_not_repeat_a_fumble_without_the_existing_cooldown(self):
        game = self.delivered()
        game.variant = "fumble"
        point = game.ball_position
        game.grab(8.1, point)
        game.release(8.2, Point(point.x - 100, point.y))
        self.assertEqual(game.variant, "plain")

    def test_relay_drag_returning_to_press_location_is_not_misread_as_a_click(self):
        game = self.delivered()
        point = game.ball_position
        game.grab(8.1, point)
        game.drag(8.2, Point(point.x - 50, point.y))
        game.release(8.3, point)
        self.assertEqual(game.phase, FetchPhase.FLIGHT)
        self.assertEqual(game.round_index, 1)

    def test_roll_pause_and_cancel_stop_without_awarding_a_delivery(self):
        game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0, mode="roll")
        game.advance(.2, game.origin)
        before = game.ball_position
        game.shift_clock(100)
        game.advance(100.3, game.origin)
        self.assertEqual(game.phase, FetchPhase.ROLL_LOOK)
        self.assertEqual(game.ball_position, before)
        game.cancel()
        game.advance(110, game.origin)
        self.assertEqual(game.ball_position, before)
        self.assertFalse(game.success)
        self.assertFalse(game.active)

    def test_edge_roll_stops_where_paws_can_reach_without_reversing(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                work = Rect(-1280, -80, 1280, 710)
                scale = 1.75
                origin = Point(-845, 160)
                game = FetchGame(origin, Bounds.for_work_area(work, scale), 0, mode="roll",
                                 scale=scale, pet_area=work, roll_direction=direction)
                start = game.ball_position
                game.grab(.1, start)
                edge = Point(start.x + direction * work.width, start.y - 100)
                game.release(.3, edge)
                landing = game.ball_position
                self.assertEqual(landing.x, game.roll_left if direction < 0 else game.roll_right)
                motion = Motion(origin.x, origin.y)
                for tick in range(400):
                    game.advance(.3 + tick / 30, Point(round(motion.x), round(motion.y)))
                    self.assertEqual(game.ball_position, landing)
                    if game.phase == FetchPhase.PICKUP:
                        break
                    if game.phase == FetchPhase.CHASE:
                        motion = game.move_pet(motion, 1 / 30)
                self.assertEqual(game.phase, FetchPhase.PICKUP)
                self.assertEqual(game.last_pet, game.target)
                self.assertEqual(game.last_pet.x, work.x if direction < 0 else work.right - game.pet_size[0])
