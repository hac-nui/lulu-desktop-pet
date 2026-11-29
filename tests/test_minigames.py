import unittest

from lulu_pet.displays import Rect
from lulu_pet.fetch_game import Bounds, FetchGame, FetchPhase
from lulu_pet.minigames import BasketGame, Hoop, RhythmGame, RhythmPhase
from lulu_pet.movement import Motion, Point


class BasketGameTests(unittest.TestCase):
    def test_a_shot_scores_exactly_once_and_only_on_clean_downward_entry(self):
        hoop = Hoop(200, 160, 100)
        game = BasketGame(hoop)
        self.assertTrue(game.throw())
        self.assertFalse(game.throw())
        game.sample((200, 180), (200, 140), 20)
        game.sample((230, 140), (230, 180), 20)
        game.sample((200, 170), (200, 182), 20)
        self.assertEqual(game.score, 0)
        game.sample((160, 140), (220, 180), 20)
        game.sample((200, 140), (200, 180), 20)
        self.assertEqual(game.score, 1)
        self.assertEqual(game.shots, 1)

    def test_three_physics_throws_recover_even_when_the_second_misses(self):
        work, origin = Rect(0, 0, 1280, 720), Point(300, 280)
        hoop = Hoop.on_display(work, origin, 1)
        basket = BasketGame(hoop)
        game = FetchGame(origin, Bounds.for_work_area(work, 1), 0,
                         offered=True, pet_area=work, basket=basket)
        motion = Motion(origin.x, origin.y)
        now = 1.0
        for number, x in enumerate((hoop.x, hoop.x + hoop.width, hoop.x), 1):
            self.assertEqual(game.phase, FetchPhase.READY)
            self.assertEqual(game.ball_position, game.initial_ball)
            game.grab(now, game.ball_position)
            above = Point(x, hoop.y - 60)
            game.drag(now + 0.1, above)
            game.release(now + 0.4, above)
            game.release(now + 0.41, above)
            game.grab(now + 0.42, game.ball_position)
            self.assertEqual(game.phase, FetchPhase.FLIGHT)
            self.assertEqual(basket.shots, number)
            now += 0.42
            for _ in range(1600):
                now += 1 / 60
                position = Point(round(motion.x), round(motion.y))
                game.advance(now, position)
                if game.phase in {FetchPhase.CHASE, FetchPhase.CARRY}:
                    motion = game.move_pet(motion, 1 / 60)
                if game.phase in {FetchPhase.READY, FetchPhase.DONE}:
                    break
            self.assertEqual(game.phase, FetchPhase.DONE if number == 3 else FetchPhase.READY)
        self.assertTrue(basket.complete)
        self.assertTrue(game.success)
        self.assertEqual(basket.score, 2)
        self.assertFalse(basket.throw())

    def test_abandoned_basketball_wait_and_active_hold_expire(self):
        work, origin = Rect(0, 0, 1280, 720), Point(300, 280)
        basket = BasketGame(Hoop.on_display(work, origin, 1))
        game = FetchGame(origin, Bounds.for_work_area(work, 1), 0,
                         offered=True, pet_area=work, basket=basket)
        game.advance(25.0, origin)
        self.assertEqual(game.phase, FetchPhase.DONE)
        self.assertEqual(basket.shots, 0)

        game = FetchGame(origin, Bounds.for_work_area(work, 1), 0,
                         offered=True, pet_area=work, basket=basket)
        game.grab(1.0, game.ball_position)
        game.advance(62.0, origin)
        self.assertEqual(game.phase, FetchPhase.DONE)
        self.assertEqual(basket.shots, 0)


class RhythmGameTests(unittest.TestCase):
    def test_demo_and_timed_input_progress_through_two_three_and_four_beats(self):
        rhythm = RhythmGame(100.0)
        now = 100.0
        for beats in (2, 3, 4):
            self.assertEqual(rhythm.phase, RhythmPhase.DEMO)
            self.assertEqual(rhythm.beats, beats)
            self.assertIsNone(rhythm.demo_beat(now + 0.3))
            self.assertEqual(rhythm.demo_beat(now + 0.6), 1)
            self.assertFalse(rhythm.press(now + 0.6, 0.27, 0.43))
            now += 3.6
            rhythm.advance(now)
            self.assertEqual(rhythm.phase, RhythmPhase.INPUT)
            self.assertFalse(rhythm.press(now, 0.79, 0.43))
            self.assertTrue(rhythm.press(now, 0.27, 0.43))
            self.assertFalse(rhythm.press(now + 0.08, 0.27, 0.43))
            offsets = rhythm.patterns[rhythm.level]
            for offset in offsets[1:]:
                self.assertTrue(rhythm.press(now + offset + 0.12, 0.27, 0.43))
            now += offsets[-1] + 0.12
            if beats < 4:
                self.assertEqual(rhythm.phase, RhythmPhase.NEXT)
                now += 0.8
                rhythm.advance(now)
        self.assertEqual(rhythm.phase, RhythmPhase.DONE)
        self.assertFalse(rhythm.press(now + 0.1, 0.27, 0.43))
        rhythm.advance(now + 10)
        self.assertEqual(rhythm.phase, RhythmPhase.CLOSED)

    def test_missed_beat_allows_one_retry_and_auto_closes(self):
        rhythm = RhythmGame(0)
        rhythm.advance(3)
        self.assertTrue(rhythm.press(3.2, 0.28, 0.42))
        self.assertFalse(rhythm.press(4.2, 0.28, 0.42))
        self.assertEqual(rhythm.phase, RhythmPhase.MISSED)
        self.assertTrue(rhythm.retry(4.3))
        self.assertFalse(rhythm.retry(4.4))
        rhythm.advance(7)
        rhythm.advance(15)
        self.assertEqual(rhythm.phase, RhythmPhase.MISSED)
        self.assertFalse(rhythm.retry(15))
        rhythm.advance(25)
        self.assertEqual(rhythm.phase, RhythmPhase.CLOSED)
