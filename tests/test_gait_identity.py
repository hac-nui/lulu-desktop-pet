import hashlib
from pathlib import Path
import unittest

from PIL import ImageChops, ImageFilter

from lulu_pet.clip_library import ClipLibrary
from lulu_pet.interaction import GaitTargets, HitZone, hit_zone


CLIPS = Path(__file__).resolve().parents[1] / "assets/lulu/clips"
HEAD = (0, 0, 192, 102)
SHOULDERS = (0, 103, 192, 150)
FEET = (0, 161, 192, 208)

# The front-facing endpoints join the existing idle, pickup and offer clips.
FRONT_POSE = {
    "gait": "ab299650f70f59065af1a34c7f55d531378b57cc5684e0f0d0688e9a7542ac1e",
    "loaded": "640e4e64f58f15c95f0a8b412ec95eee02cff4e7a8ee6623fd8fb85f3aed33a6",
}


class GaitIdentityTests(unittest.TestCase):
    def test_every_direction_animates_the_head_shoulders_and_feet_in_each_stride(self):
        library = ClipLibrary(CLIPS, cache_limit=4, compact=True)
        for prefix in FRONT_POSE:
            for side in ("left", "right"):
                name = f"{prefix}-{side}"
                self.assertEqual(library.count(name), 103)
                for start in (13, 31, 49, 67, 85):
                    phases = [library.frame(name, index / 30) for index in range(start, start + 18)]
                    for region in (HEAD, SHOULDERS, FEET):
                        distinct = {pose.crop(region).convert("RGBa").tobytes() for pose in phases}
                        self.assertGreaterEqual(len(distinct), 16, (name, start, region))
        for side in ("left", "right"):
            empty = library.frame(f"gait-{side}", 90 / 30)
            carry = library.frame(f"loaded-{side}", 90 / 30)
            self.assertNotEqual(empty.crop(HEAD).tobytes(), carry.crop(HEAD).tobytes())

    def test_front_pose_and_frame_pages_agree(self):
        library = ClipLibrary(CLIPS, cache_limit=4)
        atlas = ClipLibrary(CLIPS, cache_limit=4)
        for prefix, stamp in FRONT_POSE.items():
            for side in ("left", "right"):
                name = f"{prefix}-{side}"
                atlas.specs[name].pop("pages", None)
                endpoint = library.frame(name, 0).convert("RGBa").tobytes()
                self.assertEqual(hashlib.sha256(endpoint).hexdigest(), stamp, name)
                for index in range(103):
                    actual = library.frame(name, index / 30)
                    fallback = atlas.frame(name, index / 30)
                    self.assertEqual(actual.tobytes(), fallback.tobytes(), (name, index))
        self.assertNotEqual(library.pages, {})
        self.assertEqual(library.unavailable_pages, set())

    def test_intermediate_empty_poses_have_no_broad_second_silhouette(self):
        library = ClipLibrary(CLIPS)
        for name in ("gait-left", "gait-right"):
            for index in range(13, 85):
                alpha = library.frame(name, index / 30).getchannel("A")
                core = alpha.point(lambda value: 255 if value >= 240 else 0)
                near_core = core.filter(ImageFilter.MaxFilter(5))
                visible_fringe = alpha.point(lambda value: 255 if 96 <= value < 225 else 0)
                remote = ImageChops.subtract(visible_fringe, near_core).crop((0, 103, 192, 208))
                self.assertLessEqual(remote.histogram()[255], 40, (name, index))

    def test_directional_targets_follow_the_head_and_visible_pouch(self):
        library = ClipLibrary(CLIPS, cache_limit=4)
        for direction in ("left", "right"):
            name = f"gait-{direction}"
            targets = library.specs[name]["hit_targets"]
            self.assertEqual(len(targets), library.count(name))
            for index, coordinates in enumerate(targets):
                pose = GaitTargets(*coordinates)
                actor = library.frame(name, index / 30)
                for point in ((pose.hat_x, pose.hat_y), (pose.nose_x, pose.nose_y)):
                    self.assertGreaterEqual(actor.getpixel(point)[3], 96, (name, index, point))
                self.assertEqual(hit_zone(
                    pose.pouch_x, pose.pouch_y, *actor.size, pose), HitZone.POUCH)
            extreme = GaitTargets(*targets[86])
            self.assertLess(extreme.pouch_x, extreme.head_x)
            self.assertGreater((extreme.nose_x - extreme.head_x) * (-1 if direction == "left" else 1), 0)

    def test_support_points_follow_the_visible_shoes(self):
        library = ClipLibrary(CLIPS)
        for prefix in FRONT_POSE:
            for side in ("left", "right"):
                name = f"{prefix}-{side}"
                spec = library.specs[name]
                start, end = spec["support_exchanges"]
                self.assertTrue(0 <= start < end < 18)
                self.assertGreaterEqual(end - start, 6)
                self.assertEqual(len(spec["soles"]), library.count(name))
                for index, (x, y) in enumerate(spec["soles"]):
                    frame = library.frame(name, index / 30).getchannel("A")
                    contact = frame.crop((x-5, y-4, x+6, y+1))
                    self.assertGreaterEqual(contact.getextrema()[1], 128, (name, index))
