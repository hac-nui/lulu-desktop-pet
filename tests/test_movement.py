import unittest

from lulu_pet.movement import Motion, Point, beside_cursor, ease_toward, is_near, step_toward


class MovementTests(unittest.TestCase):
    def test_step_toward_moves_by_limited_distance(self):
        current = Point(0, 0)
        target = Point(30, 40)

        moved = step_toward(current, target, max_step=10)

        self.assertEqual(moved, Point(6, 8))

    def test_step_toward_stops_at_target(self):
        current = Point(0, 0)
        target = Point(3, 4)

        moved = step_toward(current, target, max_step=10)

        self.assertEqual(moved, target)

    def test_is_near_uses_radius(self):
        self.assertTrue(is_near(Point(0, 0), Point(3, 4), radius=5))
        self.assertFalse(is_near(Point(0, 0), Point(6, 8), radius=5))

    def test_motion_accelerates_instead_of_jumping_to_full_speed(self):
        first = ease_toward(Motion(0.0, 0.0), Point(500, 0), 0.033)
        second = ease_toward(first, Point(500, 0), 0.033)
        self.assertGreater(second.vx, first.vx)
        self.assertLess(first.vx, 190.0)
        self.assertLess(first.x, second.x - first.x)

    def test_motion_brakes_and_reaches_the_target_without_jitter(self):
        state = Motion(0.0, 0.0)
        speeds = []
        for _ in range(150):
            state = ease_toward(state, Point(140, 40), 0.033)
            speeds.append(abs(state.vx))
            self.assertLessEqual(state.x, 140.0)
        self.assertEqual(state, Motion(140.0, 40.0))
        self.assertGreater(max(speeds), speeds[-1])

    def test_cursor_target_leaves_room_for_the_pointer(self):
        cursor = Point(700, 400)
        target = beside_cursor(cursor, 192, 208, 1920, 1080)
        self.assertLess(target.x + 192, cursor.x)
        self.assertGreaterEqual(beside_cursor(Point(3, 2), 192, 208, 1920, 1080).x, 0)


if __name__ == "__main__":
    unittest.main()
