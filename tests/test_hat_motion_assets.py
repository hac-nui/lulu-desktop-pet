from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops, ImageDraw

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.companion import Action, DURATIONS
from lulu_pet.gesture_exit import gesture_exit


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"
CLIP_COUNTS = {"balance": 90, "act-protect": 57, "act-hat_tilt": 30}
MENU_COUNTS = {"act-hat": 81, "act-balance": 90}
TAP = "act-cap_guard"
ALPHA_LIMIT = [255 if value >= 96 else 0 for value in range(256)]


def visible(frame):
    return frame.convert("RGBa").tobytes()


def changed_pixels(before, after):
    return ImageChops.difference(before, after).point(ALPHA_LIMIT).histogram()[255]


def crown_center(mask):
    left, top, right, _ = mask.getbbox()
    band = mask.crop((left, top + 9, right, top + 15))
    occupied = [index % band.width + left for index, value in enumerate(band.tobytes()) if value]
    return sum(occupied) / len(occupied), top


def dark_feature(frame, scale, box):
    patch = frame.crop(tuple(value * scale for value in box))
    return [(i % patch.width, i // patch.width) for i, (r, g, b, a) in enumerate(patch.get_flattened_data())
            if r < 100 and g < 95 and b < 95 and a > 220]


class HatMotionAssetTests(unittest.TestCase):
    def setUp(self):
        self.library = ClipLibrary(ASSETS / "clips", cache_limit=1)
        with Image.open(ASSETS / "idle/frame_001.png") as idle:
            self.idle = idle.convert("RGBA")

    def frames(self, name):
        return [self.library.frame(name, i / 30) for i in range(self.library.count(name))]

    def test_orange_moves_with_the_head_and_the_forepaws_stay_at_the_torso(self):
        shoes = self.idle.crop((0, 166, 192, 208)).convert("RGBa")
        for name in ("balance", "act-hat_tilt"):
            with self.subTest(clip=name):
                count = CLIP_COUNTS[name]
                self.assertEqual(self.library.count(name), count)
                self.assertNotIn("fallback_file", self.library.specs[name])
                frames = self.frames(name)
                self.assertEqual(visible(frames[0]), visible(self.idle))
                self.assertEqual(visible(frames[-1]), visible(self.idle))
                self.assertGreaterEqual(len(set(map(visible, frames))), count - 2)

                paws = [f.getchannel("A").crop((137, 122, 160, 161)) for f in frames]
                self.assertGreater(max(changed_pixels(paws[0], mask) for mask in paws), 65)
                self.assertLess(max(changed_pixels(a, b) for a, b in zip(paws, paws[1:])), 150)

                for frame in frames:
                    self.assertEqual(visible(frame.crop((55, 138, 83, 159))),
                                     visible(self.idle.crop((55, 138, 83, 159))))
                    current_shoes = frame.crop((0, 166, 192, 208)).convert("RGBa")
                    self.assertEqual(current_shoes.getchannel("a").tobytes(), shoes.getchannel("a").tobytes())
                    self.assertTrue(all(maximum <= 1 for _, maximum in
                                        ImageChops.difference(current_shoes, shoes).getextrema()))
                    silhouette = frame.getchannel("A").point(ALPHA_LIMIT)
                    head = silhouette.crop((0, 30, 192, 110))
                    rows = head.tobytes()
                    widest_row = max(rows[i:i + head.width].count(255) for i in range(0, len(rows), head.width))
                    self.assertLessEqual(widest_row, 104)
                    self.assertFalse(silhouette.crop((0, 24, 37, 107)).getbbox())
                    self.assertFalse(silhouette.crop((154, 24, 192, 107)).getbbox())

    def test_protect_ducks_behind_a_round_paw_and_peeks_before_unwinding(self):
        frames = self.frames("act-protect")
        self.assertEqual(len(frames), CLIP_COUNTS["act-protect"])
        self.assertEqual(visible(frames[0]), visible(self.idle))
        self.assertEqual(visible(frames[-1]), visible(self.idle))
        cheek = (138, 89, 158, 119)
        rest_alpha = frames[0].getchannel("A")
        tucked_alpha = frames[23].getchannel("A")
        self.assertGreater(crown_center(tucked_alpha)[1] - crown_center(rest_alpha)[1], 5)
        self.assertGreater(changed_pixels(rest_alpha.crop(cheek), tucked_alpha.crop(cheek)), 65)
        self.assertGreater(changed_pixels(rest_alpha.crop(cheek), frames[38].getchannel("A").crop(cheek)), 65)
        eyes = (43, 48, 128, 102)
        self.assertGreater(len(dark_feature(frames[0], 1, eyes)), 100)
        self.assertLess(len(dark_feature(frames[23], 1, eyes)), 15)
        self.assertGreater(len(dark_feature(frames[38], 1, eyes)), 45)
        details = [self.library.detail_frame(("act-protect", i)) for i in range(len(frames))]
        for density, track in enumerate((frames, details), 1):
            for index, frame in enumerate(track):
                with self.subTest(density=density, frame=index):
                    self.assertIsNotNone(frame)
                    silhouette = frame.resize((377, 409), Image.Resampling.LANCZOS).getchannel("A").point(ALPHA_LIMIT)
                    self.assertEqual(silhouette.getbbox()[3], 368)
                    ImageDraw.floodfill(silhouette, (0, 0), 128)
                    self.assertEqual(silhouette.histogram()[0], 0)
                    ImageDraw.floodfill(silhouette, (188, 175), 128)
                    self.assertEqual(silhouette.histogram()[255], 0)

    def test_balance_corrects_the_orange_in_both_directions(self):
        balance = [crown_center(frame.getchannel("A").point(ALPHA_LIMIT)) for frame in self.frames("balance")]
        self.assertLess(max(y for _, y in balance[:12]) - balance[0][1], 3)
        self.assertGreater(max(x for x, _ in balance) - balance[0][0], 5)
        self.assertGreater(balance[0][0] - min(x for x, _ in balance), 5)

    def test_direct_tap_nudges_the_fruit_before_the_round_upward_glance(self):
        base = self.frames(TAP)
        self.assertEqual(len(base) / self.library.fps, DURATIONS[Action.CAP_GUARD])
        self.assertEqual(visible(base[0]), visible(self.idle))
        self.assertEqual(visible(base[-1]), visible(self.idle))
        self.assertGreaterEqual(len(set(map(visible, base))), len(base) - 2)
        hits = [self.library.hit_targets((TAP, i)) for i in range(len(base))]
        self.assertTrue(all(hits))
        self.assertEqual(hits[-1], hits[0])
        self.assertIn(hits[3].hat_x - hits[0].hat_x, range(5, 11))
        self.assertTrue(all(abs(hit.hat_y - hits[0].hat_y) <= 4 for hit in hits))

        for scale, frames in ((1, base), (2, [self.library.detail_frame((TAP, i)) for i in range(len(base))])):
            self.assertTrue(all(frames))
            rest = frames[0]
            for i, (frame, hit) in enumerate(zip(frames, hits, strict=True)):
                with self.subTest(scale=scale, frame=i):
                    r, g, b, a = frame.getpixel((scale * hit.hat_x, scale * hit.hat_y))
                    self.assertGreaterEqual(a, 245)
                    self.assertGreater(r - g, 30)
                    self.assertGreater(g - b, 30)

                    # The paw stays on the torso and the fixed accessories
                    # and floor contact use the exact same plate throughout.
                    for box in ((45, 130, 83, 164), (0, 167, 192, 208)):
                        crop = tuple(value * scale for value in box)
                        self.assertEqual(visible(frame.crop(crop)), visible(rest.crop(crop)))
                    for box in ((64, 49, 87, 74), (101, 49, 128, 74)):
                        pupil = dark_feature(frame, scale, box)
                        self.assertTrue(pupil)
                        xs, ys = zip(*pupil)
                        height, width = max(ys) - min(ys) + 1, max(xs) - min(xs) + 1
                        self.assertGreaterEqual(height, 7 * scale)
                        self.assertGreaterEqual(height / width, .66)
                        if i == 6:
                            rest_eye = dark_feature(rest, scale, box)
                            old_y = sum(y for _, y in rest_eye) / len(rest_eye)
                            self.assertGreater(old_y - sum(ys) / len(ys), 2 * scale)

                    opening = dark_feature(frame, scale, (75, 83, 116, 108))
                    if opening:
                        mouth_y = [y for _, y in opening]
                        self.assertLessEqual(max(mouth_y) - min(mouth_y) + 1, 7 * scale)
                    if i == 18:
                        neutral_mouth = dark_feature(rest, scale, (75, 83, 116, 108))
                        self.assertLess(len(opening), len(neutral_mouth) / 2)

        paws = [frame.getchannel("A").crop((135, 120, 155, 161)) for frame in base]
        self.assertGreater(max(changed_pixels(paws[0], paw) for paw in paws), 65)
        self.assertLess(max(changed_pixels(a, b) for a, b in zip(paws, paws[1:])), 100)

    def test_menu_clips_start_and_finish_at_the_same_stance(self):
        for name, count in MENU_COUNTS.items():
            with self.subTest(clip=name):
                self.assertEqual(self.library.count(name), count)
                frames = self.frames(name)
                self.assertEqual(visible(frames[0]), visible(self.idle))
                self.assertEqual(visible(frames[-1]), visible(self.idle))
                if name == "act-hat":
                    sole_region = (0, 175, 192, 208)
                    shoes = self.idle.getchannel("A").crop(sole_region).tobytes()
                    self.assertTrue(all(frame.getchannel("A").crop(sole_region).tobytes() == shoes
                                        for frame in frames))

    def test_adjust_hit_targets_follow_the_visible_orange_at_both_asset_sizes(self):
        name = "act-hat"
        frames = self.frames(name)
        self.assertEqual(len(frames) / self.library.fps, DURATIONS[Action.HAT])
        for index, frame in enumerate(frames):
            token = (name, index)
            with self.subTest(frame=index):
                target = self.library.hit_targets(token)
                self.assertIsNotNone(target)
                xy = target.hat_x, target.hat_y
                for pose, scale in ((frame, 1), (self.library.detail_frame(token), 2)):
                    self.assertIsNotNone(pose)
                    red, green, blue, alpha = pose.getpixel(tuple(pos * scale for pos in xy))
                    self.assertGreater(alpha, 220)
                    self.assertGreater(red - green, 30)
                    self.assertGreater(green - blue, 30)
        start = self.library.hit_targets((name, 0))
        catch = self.library.hit_targets((name, 42))
        self.assertLess(catch.hat_x, start.hat_x - 25)
        self.assertGreater(catch.hat_y, start.hat_y + 25)
        self.assertEqual(self.library.hit_targets((name, len(frames) - 1)), start)

    def test_top_has_crouch_detachment_and_cushioned_landing(self):
        frames = self.frames("act-balance")
        masks = [frame.getchannel("A").point(ALPHA_LIMIT) for frame in frames]
        resting = masks[0].getbbox()
        crouched = masks[23].getbbox()
        self.assertGreaterEqual(crouched[1] - resting[1], 10)
        self.assertLessEqual(crouched[0], resting[0] - 12)
        self.assertGreaterEqual(crouched[2], resting[2] + 12)
        self.assertLess(masks[34].getbbox()[1], resting[1])

        airborne = masks[42].copy()
        fruit = self.library.hit_targets(("act-balance", 42))
        ImageDraw.floodfill(airborne, (fruit.hat_x, fruit.hat_y), 0)
        removed = ImageChops.difference(masks[42], airborne).getbbox()
        self.assertIsNotNone(removed)
        self.assertGreaterEqual(removed[1], 1)
        self.assertGreaterEqual(airborne.getbbox()[1] - removed[3], 12)

        landing = self.library.hit_targets(("act-balance", 51))
        cushion = self.library.hit_targets(("act-balance", 57))
        self.assertGreaterEqual(cushion.head_y - landing.head_y, 10)
        for index, mask in enumerate(masks):
            with self.subTest(frame=index):
                depth = resting[3] - mask.getbbox()[3]
                self.assertIn(depth, range(-2, 9) if 33 <= index <= 38 else range(-2, 2))

    def test_top_hit_targets_follow_the_opaque_fruit_throughout_the_performance(self):
        for index, frame in enumerate(self.frames("act-balance")):
            with self.subTest(frame=index):
                token = ("act-balance", index)
                hit = self.library.hit_targets(token)
                for pose, scale in ((frame, 1), (self.library.detail_frame(token), 2)):
                    self.assertIsNotNone(pose)
                    red, green, blue, alpha = pose.getpixel((scale * hit.hat_x, scale * hit.hat_y))
                    self.assertGreaterEqual(alpha, 245)
                    self.assertGreater(red - green, 30)
                    self.assertGreater(green - blue, 30)

    def test_top_menu_pose_and_release_are_independent_of_the_dance_interlude(self):
        animator = SpriteAnimator.__new__(SpriteAnimator)
        animator.last_action = "none"
        animator.clips = self.library
        for name in ("act-balance", "balance"):
            self.assertEqual(animator._dense_frame(name, 42 / 30).info["lulu_frame"], (name, 42))
        for index, target in ((24, 0), (42, 89)):
            release = gesture_exit(self.library, "act-balance", ("act-balance", index), "lift", 1, None)
            self.assertEqual(release.segments, (("act-balance", index, target),))

    def test_missing_orange_atlases_show_the_original_neutral_stance(self):
        with TemporaryDirectory() as directory:
            with self.assertLogs("lulu_pet.clip_library", level="WARNING"):
                library = ClipLibrary(Path(directory))
            animator = SpriteAnimator.__new__(SpriteAnimator)
            animator.last_action = "none"
            animator.clips = library
            animator.images = {("idle", 0): self.idle}
            for clip in (*CLIP_COUNTS, TAP, "act-hat", "act-balance"):
                with self.subTest(clip=clip):
                    action = clip if clip == "act-balance" else clip.removeprefix("act-")
                    self.assertIs(animator._dense_frame(action, .3), self.idle)
