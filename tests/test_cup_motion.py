from pathlib import Path
import unittest

from PIL import Image, ImageFilter

from lulu_pet.clip_library import ClipLibrary


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"
CUP_CLIPS = ("rest-cup-enter", "rest-cup-hold", "rest-cup-close", "story-cup-steady", "drink-thanks", "drink-sip")


def visible(image):
    return image.convert("RGBa").tobytes()


class CupMotionTests(unittest.TestCase):
    def setUp(self):
        self.library = ClipLibrary(ASSETS / "clips")

    def frame(self, name, index):
        return self.library.frame(name, index / self.library.fps)

    def test_story_and_reminders_keep_their_painted_joins(self):
        cup = visible(self.frame("rest-cup-hold", 0))
        with Image.open(ASSETS / "idle/frame_001.png") as image:
            idle = visible(image.convert("RGBA"))
        self.assertEqual(visible(self.frame("rest-cup-enter", 0)), idle)
        self.assertEqual(visible(self.frame("rest-cup-close", 26)), idle)
        for name, index in (("rest-cup-enter", 35), ("rest-cup-close", 0),
                            ("rest-cup-hold", 47), ("story-cup-steady", 0),
                            ("story-cup-steady", 71), ("drink-thanks", 0),
                            ("drink-thanks", 41), ("drink-sip", 0), ("drink-sip", 89)):
            with self.subTest(name=name, index=index):
                self.assertEqual(visible(self.frame(name, index)), cup)

    def test_detail_story_shares_the_same_rest_and_cup_endpoints(self):
        def detail(name, index):
            return visible(self.library.detail_frame((name, index)))
        with Image.open(ASSETS / "daily-detail/idle-frame_001.png") as image:
            idle = visible(image.convert("RGBA"))
        self.assertEqual(detail("rest-cup-enter", 0), idle)
        self.assertEqual(detail("rest-cup-close", 26), idle)
        held = detail("rest-cup-hold", 0)
        for name, index in (("rest-cup-enter", 35), ("rest-cup-close", 0),
                            ("rest-cup-hold", 47), ("story-cup-steady", 0),
                            ("story-cup-steady", 71), ("drink-thanks", 0),
                            ("drink-thanks", 41), ("drink-sip", 0), ("drink-sip", 89)):
            with self.subTest(name=name, index=index):
                self.assertEqual(detail(name, index), held)

    def test_hold_moves_the_leaf_while_cup_hands_and_feet_stay_put(self):
        hold = self.frame("rest-cup-hold", 0)
        leaf = (0, 15, 192, 43)
        body = (0, 108, 192, 208)
        poses = [self.frame("rest-cup-hold", index) for index in range(48)]
        self.assertNotEqual(visible(poses[12].crop(leaf)), visible(hold.crop(leaf)))
        self.assertTrue(all(visible(pose.crop(body)) == visible(hold.crop(body)) for pose in poses))

    def test_thanks_nod_keeps_the_cup_and_arms_anchored(self):
        hold = self.frame("rest-cup-hold", 0)
        face = (52, 48, 130, 104)
        body = (0, 110, 192, 208)
        self.assertNotEqual(visible(self.frame("drink-thanks", 13).crop(face)), visible(hold.crop(face)))
        for index in range(42):
            self.assertEqual(visible(self.frame("drink-thanks", index).crop(body)), visible(hold.crop(body)), index)

    def test_steep_tilt_keeps_the_dark_cup_bowl_and_the_gap_between_feet(self):
        # The restored performance moves the dark interior up and to the right.
        centers = [(85, 133), (89, 133), (90, 131), (92, 132), (92, 131), (92, 127), (93, 122)]
        for index, (x, y) in enumerate(centers, 31):
            with self.subTest(index=index):
                pose = self.frame("story-cup-steady", index)
                bowl = pose.crop((x - 1, y - 1, x + 2, y + 2))
                self.assertTrue(all(a >= 240 and g < 190 and g > r + 10 and g > b
                                    for r, g, b, a in bowl.get_flattened_data()))
                foot_gap = pose.getchannel("A").crop((84, 180, 103, 187))
                self.assertEqual(foot_gap.getextrema()[0], 0)

    def test_pickup_and_put_away_keep_the_shoulder_hip_and_elbow_intact(self):
        for name, indices in (("rest-cup-enter", range(14, 30)), ("rest-cup-close", range(5, 16))):
            for index in indices:
                with self.subTest(name=name, index=index):
                    pose = self.frame(name, index)
                    shoulder = pose.crop((111, 106, 121, 122))
                    # The folded arm has a brown contact shadow. Slate studio pixels
                    # or a transparent hole in the inner shoulder indicate a matte error.
                    self.assertFalse(any(a >= 160 and b > r and g > r for r, g, b, a in shoulder.get_flattened_data()))
                    self.assertEqual(pose.getchannel("A").crop((113,115,121,123)).getextrema(), (255,255))
                    alpha = pose.getchannel("A")
                    self.assertGreaterEqual(alpha.getpixel((118, 139)), 240)
                    nearby_core = alpha.point(lambda a: 255 if a >= 240 else 0).filter(ImageFilter.MaxFilter(7))
                    hip = (123, 144, 192, 161)
                    self.assertFalse(any(96 <= a < 240 and not core for a, core in
                                         zip(alpha.crop(hip).get_flattened_data(), nearby_core.crop(hip).get_flattened_data())))

    def test_each_paged_pose_matches_its_atlas_fallback(self):
        for name in CUP_CLIPS:
            spec = self.library.specs[name]
            self.assertIn("pages", spec)
            with Image.open(ASSETS / "clips" / spec["file"]) as atlas:
                for index in range(spec["frames"]):
                    with self.subTest(name=name, index=index):
                        x, y = index % 8 * 192, index // 8 * 208
                        fallback = atlas.crop((x, y, x + 192, y + 208))
                        page = self.frame(name, index)
                        self.assertIs(page, self.library.pages.get((spec["pages"], name, index)))
                        self.assertEqual(visible(page), visible(fallback))


if __name__ == "__main__":
    unittest.main()
