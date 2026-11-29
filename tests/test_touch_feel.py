import unittest

from lulu_pet.motion_feel import TouchFeel


class TouchFeelTests(unittest.TestCase):
    def test_head_follows_either_side_without_snapping(self):
        for x, sign in ((55, -1), (137, 1)):
            with self.subTest(x=x):
                touch = TouchFeel(0)
                touch.begin(0, x, 75)
                first = touch.sample(1 / 30, True)
                for tick in range(2, 31):
                    final = touch.sample(tick / 30, True)
                self.assertGreater(first * sign, 0)
                self.assertGreater(final * sign, first * sign)
                self.assertLessEqual(abs(final), 3)

    def test_release_waits_briefly_then_returns_to_neutral(self):
        touch = TouchFeel(0)
        touch.begin(0, 50, 75)
        for tick in range(31):
            touch.sample(tick / 30, True)
        before = touch.offset
        touch.end(1)
        self.assertAlmostEqual(touch.sample(1.1, True), before, places=5)
        for tick in range(1, 61):
            result = touch.sample(1.1 + tick / 30, True)
        self.assertLess(abs(result), 0.001)

    def test_fast_short_reversals_protect_but_jitter_and_slow_strokes_do_not(self):
        for interval, distance, expected in ((0.05, 10, True), (0.4, 10, False), (0.01, 1, False)):
            touch = TouchFeel(0)
            touch.begin(0, 80, 75)
            results = [touch.move((i + 1) * interval, 80 + (distance if i % 2 == 0 else 0), 75)
                       for i in range(4)]
            self.assertEqual(results[-1], expected)

    def test_pause_moves_touch_clock_and_clearing_prevents_stale_motion(self):
        touch = TouchFeel(0)
        touch.begin(0, 60, 75)
        touch.sample(0.1, True)
        touch.end(0.1)
        touch.shift_clock(100)
        self.assertEqual(touch.released_at, 100.1)
        self.assertLess(touch.sample(100.2, True), 0)
        self.assertEqual(touch.sample(100.3, False), 0)
        self.assertIsNone(touch.pointer)
        self.assertFalse(touch.move(100.4, 70, 75))

    def test_sampling_is_frame_rate_independent(self):
        results = []
        for fps in (30, 60, 120):
            touch = TouchFeel(0)
            touch.begin(0, 45, 75)
            for tick in range(1, fps + 1):
                result = touch.sample(tick / fps, True)
            results.append(result)
        self.assertLess(max(results) - min(results), 0.0001)
