"""回归 wake 起手掌缘，以及从 motion.13 继承的动作锚点。"""

from pathlib import Path
import unittest

import cv2
import numpy as np
from PIL import Image

from lulu_pet.clip_library import ClipLibrary
from lulu_pet.desktop_image import color_key_image


CLIPS = Path(__file__).resolve().parents[1] / "assets/lulu/clips"
OLD_ATLAS = "wake-motion7-arms.webp"
NEW_ATLAS = "wake-motion14-palm-edges.webp"
REPAIRED = range(32, 36)


def palm_shell(frame):
    alpha = np.asarray(frame.getchannel("A"))
    distance = cv2.distanceTransform(np.uint8(alpha < 205), cv2.DIST_L2, 5)
    shell = (alpha > 12) & (alpha < 205) & (distance > 1.4)
    return int(shell[95:136, :68].sum() + shell[95:136, 124:].sum())


class WakePalmEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = ClipLibrary(CLIPS)
        cls.before = cls.library._decode("wake", OLD_ATLAS, 48)
        cls.after = cls.library._decode("wake", NEW_ATLAS, 48)

    def test_only_four_takeoff_frames_change_and_only_near_the_palms(self):
        changed = {i for i, (old, new) in enumerate(zip(self.before, self.after, strict=True))
                   if old.tobytes() != new.tobytes()}
        self.assertEqual(changed, set(REPAIRED))
        for i in REPAIRED:
            with self.subTest(index=i):
                difference = np.any(np.asarray(self.before[i]) != np.asarray(self.after[i]), axis=2)
                self.assertFalse(difference[:96].any())
                self.assertFalse(difference[136:].any())
                self.assertFalse(difference[:, 68:124].any())
                self.assertLess(palm_shell(self.after[i]), palm_shell(self.before[i]) * .35)

    def test_desktop_palms_extend_in_order_from_the_shared_anchor(self):
        left, right = [], []
        for i in range(31, 37):
            pose = self.after[i].resize((377, 409), Image.Resampling.LANCZOS)
            alpha = np.asarray(color_key_image(pose).getchannel("A"))[198:247]
            _, xs = np.where(alpha)
            left.append(int(xs.min()))
            right.append(int(xs.max()))
        for steps in (left[::-1], right):
            self.assertTrue(all(0 < b - a <= 10 for a, b in zip(steps, steps[1:])), steps)


if __name__ == "__main__":
    unittest.main()
