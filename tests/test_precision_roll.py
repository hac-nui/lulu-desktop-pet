from math import sqrt
from pathlib import Path
import random
import unittest

from lulu_pet.action_director import ActionDirector
from lulu_pet.behavior_options import BehaviorOptions
from lulu_pet.companion import Action
from lulu_pet.displays import Rect
from lulu_pet.movement import Point
from lulu_pet.precision_roll import PrecisionRoll, RollLane, RollPhase


class PrecisionRollTests(unittest.TestCase):
    def setUp(self):
        work = Rect(-1600, 0, 1600, 900)
        actor = Rect(-1450, 220, 384, 416)
        self.game = PrecisionRoll(RollLane.on_display(work, actor, 594, 2), 0)

    def pull(self, fraction, now):
        start = self.game.ball_position
        lane = self.game.lane
        pointer = Point(start.x - round(lane.direction * lane.pull_limit * fraction), start.y + 150)
        self.assertTrue(self.game.grab(now, start))
        self.game.drag(pointer)
        self.assertEqual(self.game.ball_position.y, start.y)
        self.game.release(now + .1, pointer)

    def test_three_shots_score_only_after_the_orange_stops(self):
        game = self.game
        for shot, (power, expected_score) in enumerate(((sqrt(.43), 1), (1, 1), (sqrt(.59), 2))):
            now = shot * 4.0
            self.pull(power, now)
            self.assertEqual(game.phase, RollPhase.ROLL)
            self.assertFalse(game.grab(now + .2, game.ball_position))
            game.advance(now + .1 + game.duration * .55)
            if shot == 1:
                self.assertGreater(game.x, game.target[0] - game.target[1])
            self.assertEqual(game.score, (0, 1, 1)[shot])
            game.advance(now + 2)
            self.assertEqual(game.phase, RollPhase.FEEDBACK)
            self.assertEqual(game.score, expected_score)
            game.advance(now + 2 + game.feedback_seconds + .01)
        self.assertEqual(game.phase, RollPhase.RESULTS)
        self.assertEqual(game.shot, 3)
        game.advance(game.phase_at + game.result_seconds)
        self.assertEqual(game.phase, RollPhase.CLOSED)

    def test_forward_pull_and_tap_leave_the_attempt_available(self):
        for power in (0, -.5, .01):
            self.pull(power, 1)
            self.assertEqual(self.game.phase, RollPhase.READY)
            self.assertEqual(self.game.shots, 0)
            self.assertEqual(self.game.ball_position, self.game.lane.start)

    def test_target_requires_room_for_the_whole_fruit(self):
        game = self.game
        center, half = game.target
        near_rim = center + half - game.lane.radius * .5
        power = sqrt((near_rim - game.lane.start.x) / game.lane.distance)
        self.pull(power, 0)
        game.advance(2)
        self.assertLess(abs(game.x - center), half)
        self.assertFalse(game.hit)

    def test_lane_mirrors_on_actual_available_space_and_rejects_tiny_work_area(self):
        work = Rect(-1800, -600, 1800, 1000)
        lane = RollLane.on_display(work, Rect(-400, 0, 384, 416), 374, 2)
        self.assertEqual(lane.direction, -1)
        self.assertGreater(lane.start.x - lane.distance - lane.radius, work.x)
        self.assertIsNone(RollLane.on_display(Rect(0, 0, 490, 550), Rect(50, 40, 384, 416), 414, 2))


class IdleHabitsTests(unittest.TestCase):
    def test_authored_pool_offers_both_in_normal_and_neither_in_work_or_reduced(self):
        assets = Path(__file__).resolve().parents[1] / "assets/lulu"
        new_habits = {Action.IDLE_STRETCH, Action.IDLE_CHEEK}
        for pool, reduced, expected in (("solitary", False, new_habits), ("work-idle", False, set()),
                                        ("solitary", True, set())):
            director = ActionDirector(assets, random.Random(11), BehaviorOptions(reduced_motion=reduced))
            actions = {director.choose(pool, 100) for _ in range(100)}
            self.assertEqual(actions & new_habits, expected)
