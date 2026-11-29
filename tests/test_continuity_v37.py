from pathlib import Path
import unittest

from PIL import Image
from lulu_pet.animation import SpriteAnimator


ASSETS = Path(__file__).resolve().parents[1]/'assets/lulu'


def visible(image):
    return image.convert('RGBa').tobytes()


class ContinuityTests(unittest.TestCase):
    def test_drag_takeover_starts_from_the_current_sleep_or_wake_pose(self):
        for action, age in (('sleep', .3), ('sleep', 2.1), ('wake', .6)):
            with self.subTest(action=action, age=age):
                animator = self.animator()
                before = animator._dense_frame(action, age)
                animator.dense_token = before.info['lulu_frame']
                self.assertEqual(visible(animator._dense_frame('lift', 0)), visible(before))

    def animator(self):
        paths = {p.name: sorted(p.glob('frame_*.png')) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob('frame_*.png'))}
        return SpriteAnimator(paths, 0)

    def test_carrying_a_meal_preserves_the_hand_and_food_pose(self):
        for age in (.3, 2, 4.3):
            animator = self.animator()
            before = animator._dense_frame('feed', age)
            animator.dense_token = before.info['lulu_frame']
            self.assertEqual(visible(animator._dense_frame('lift', 0)), visible(before))
            self.assertEqual(visible(animator._dense_frame('lift', 1)), visible(before))

    def test_interruptions_use_a_bounded_duration_proportional_to_remaining_motion(self):
        durations = []
        for index in (3, 30):
            animator = self.animator()
            animator.dense_token = ('rest-cup-enter', index)
            animator.finish_ground(10)
            durations.append(animator.exit_finishes_at-10)
            deadline = animator.exit_finishes_at
            animator.finish_ground(10.03)
            self.assertEqual(animator.exit_finishes_at, deadline)
        self.assertGreater(durations[1], durations[0])
        self.assertTrue(all(.15 <= value <= .85 for value in durations))

    def test_work_rituals_and_focus_return_to_the_same_idle_anchor(self):
        animator = self.animator()
        idle = visible(animator.clips.frame('rest-look', 0))
        for action, duration in (('work_begin', 2.8), ('work_end', 4.2), ('work_breathe', 4)):
            with self.subTest(action=action):
                self.assertEqual(visible(animator._dense_frame(action, 0)), idle)
                self.assertEqual(visible(animator._dense_frame(action, duration)), idle)

    def test_accessory_motion_leaves_the_face_and_feet_exactly_untouched(self):
        from lulu_pet.animation import sway_accessory
        with Image.open(ASSETS/'idle/frame_001.png') as original:
            original = original.convert('RGBA')
        changed = sway_accessory(original, .6)
        self.assertEqual(visible(changed.crop((0, 0, 192, 120))), visible(original.crop((0, 0, 192, 120))))
        self.assertEqual(visible(changed.crop((0, 170, 192, 208))), visible(original.crop((0, 170, 192, 208))))
        self.assertNotEqual(visible(changed), visible(original))
