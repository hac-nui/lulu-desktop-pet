import unittest
from unittest.mock import patch

from lulu_pet.fetch_game import Bounds, FetchGame, FetchPhase, choose_variant
from lulu_pet.movement import Point


class FetchVariationTests(unittest.TestCase):
    def make_game(self, variant):
        game = FetchGame(Point(500, 300), Bounds(160, 80, 1020, 540), 0, variant=variant)
        game.advance(1.4, game.origin)
        game.grab(1.5, game.ball_position)
        game.release(1.6, game.ball_position)
        for tick in range(120):
            game.advance(1.6 + tick / 30, game.origin)
            if game.phase != FetchPhase.FLIGHT:
                break
        return game

    def test_inspection_is_short_and_only_once_per_round(self):
        game = self.make_game("inspect")
        self.assertEqual(game.phase, FetchPhase.INSPECT)
        game.advance(game.phase_at + 0.66, game.origin)
        self.assertEqual(game.phase, FetchPhase.CHASE)
        game.grab(game.last_at + 0.1, game.ball_position)
        game.release(game.last_at + 0.2, game.ball_position)
        game.advance(game.last_at + 2.1, game.origin)
        self.assertEqual(game.phase, FetchPhase.CHASE)
        self.assertEqual(game.deadline, 24)

    def test_fumble_rolls_a_little_and_still_completes(self):
        game = self.make_game("fumble")
        self.assertEqual(game.phase, FetchPhase.CHASE)
        game.advance(6, game.target)
        self.assertEqual(game.phase, FetchPhase.FUMBLE)
        before = game.ball_position
        game.advance(6.4, game.last_pet)
        self.assertNotEqual(game.ball_position, before)
        self.assertTrue(game.bounds.contains(game.ball_position))
        game.advance(6.8, game.last_pet)
        self.assertEqual(game.phase, FetchPhase.PICKUP)
        game.advance(7.7, game.last_pet)
        self.assertEqual(game.phase, FetchPhase.CARRY)
        game.advance(8, game.origin)
        self.assertTrue(game.delivered)
        game.accept(8.5)
        self.assertTrue(game.success)
        self.assertEqual(game.deadline, 24)

    def test_extra_phases_pause_and_timeout_normally(self):
        for variant, phase in (("inspect", FetchPhase.INSPECT), ("fumble", FetchPhase.FUMBLE)):
            game = self.make_game(variant)
            if variant == "fumble":
                game.advance(6, game.target)
            self.assertEqual(game.phase, phase)
            before = game.ball_position
            game.shift_clock(100)
            game.advance(game.last_at, game.last_pet)
            self.assertEqual(game.ball_position, before)
            game.advance(125, game.last_pet)
            self.assertFalse(game.active)
            self.assertFalse(game.success)

    def test_flair_cooldown_and_no_back_to_back_same_flair(self):
        self.assertEqual(choose_variant("inspect", False), "plain")
        with patch("lulu_pet.fetch_game.random.choice", side_effect=lambda values: values[-1]):
            self.assertEqual(choose_variant("inspect"), "fumble")
            self.assertEqual(choose_variant("fumble"), "inspect")
