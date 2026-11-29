import unittest

from lulu_pet.companion import Action, DURATIONS
import test_work_touch_preview as touch_preview


class FeedTailPreviewTests(unittest.TestCase):
    setUp = touch_preview.WorkTouchPreviewTests.setUp
    event = touch_preview.WorkTouchPreviewTests.event
    act = touch_preview.WorkTouchPreviewTests.act
    paint = touch_preview.WorkTouchPreviewTests.paint

    def test_pouch_click_has_one_hands_down_smile_then_idle(self):
        pointer = self.event(60, 145)
        self.act(101, self.pet._on_press, pointer)
        self.act(101.05, self.pet._on_release, pointer)
        self.assertEqual(self.pet.companion.action, Action.FEED)
        end = 101.05 + DURATIONS[Action.FEED]
        self.paint(end - 18 / 30)
        smiling = self.pet.animator.clips.frame("feed-close", 23 / 30)
        neutral = self.pet.animator.clips.frame("feed-close", 41 / 30)
        mouth = (87, 89, 106, 105)
        self.assertNotEqual(smiling.crop(mouth).tobytes(), neutral.crop(mouth).tobytes())
        self.assertEqual(self.pet.animator.dense_token[0], "feed-close")
        self.paint(end - 1 / 30)
        self.assertEqual(self.pet.animator.dense_token[0], "feed-close")
        cooldown = self.pet.companion.feed_available_at
        for tick in range(1, 33):
            self.paint(end + tick / 30)
            self.assertEqual(self.pet.companion.action, Action.NONE)
            token = self.pet.animator.dense_token
            self.assertNotEqual((token or ("", 0))[0], "touch-relax-exit")
            self.assertEqual(self.pet.companion.feed_available_at, cooldown)
