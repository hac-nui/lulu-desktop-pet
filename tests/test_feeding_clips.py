import hashlib
import json
from pathlib import Path
import re
import unittest

from PIL import Image, ImageChops, ImageStat

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.desktop_image import color_key_image


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"
BASELINE = {
    "feed-open": ("feed-open-motion12.webp", 48),
    "feed-eat": ("feed-eat-bite-motion6.webp", 72),
    "feed-close": ("feed-close-motion12.webp", 42),
}
HAND = (38, 104, 91, 150)


def frame_pixels(image):
    return image.convert("RGBa").tobytes()


def hand_jumps(frames):
    crops = [frame.crop(HAND).convert("RGBa") for frame in frames]
    hands = [Image.frombytes("RGBA", crop.size, crop.tobytes()) for crop in crops]
    return [
        sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 4
        for a, b in zip(hands, hands[1:])
    ]


def rind_pixels(frame):
    return sum(r > 217 and b > 100 and g > 129 and r > b + 11 and a > 230
               for r, g, b, a in frame.crop((75, 90, 103, 124)).getdata())


def dark_components(frame, bounds, minimum_area):
    crop = frame.crop(bounds)
    ink = {(index % crop.width, index // crop.width)
           for index, (r, g, b, a) in enumerate(crop.getdata())
           if r < 115 and g < 99 and b < 78 and a > 160}
    regions = 0
    while ink:
        stack = [ink.pop()]
        area = 0
        while stack:
            x, y = stack.pop()
            area += 1
            for pixel in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if pixel in ink:
                    ink.remove(pixel)
                    stack.append(pixel)
        regions += area >= minimum_area
    return regions


def opaque_runs_are_connected(mask):
    pixels = mask.tobytes()
    rows = [list(re.finditer(rb"\xff+", pixels[offset:offset + mask.width]))
            for offset in range(0, len(pixels), mask.width)]
    center_y = mask.height // 2
    center_x = mask.width // 2
    center_interval = next(i for i, span in enumerate(rows[center_y]) if span.start() <= center_x < span.end())
    pending = [(center_y, center_interval)]
    visited = set(pending)
    while pending:
        y, index = pending.pop()
        span = rows[y][index]
        for neighbor in (y - 1, y + 1):
            if 0 <= neighbor < len(rows):
                for i, run in enumerate(rows[neighbor]):
                    token = neighbor, i
                    if max(span.start(), run.start()) < min(span.end(), run.end()) and token not in visited:
                        visited.add(token)
                        pending.append(token)
    return len(visited) == sum(map(len, rows))


class FeedingClipTests(unittest.TestCase):
    def setUp(self):
        self.library = ClipLibrary(ASSETS / "clips")

    def test_new_meal_uses_lossless_pages_with_matching_atlas_fallback(self):
        for name, (_, count) in BASELINE.items():
            spec = self.library.specs[name]
            self.assertEqual(spec["file"], f"{name}-motion16.webp")
            self.assertEqual(spec["pages"], Path(spec["file"]).stem + "-pages.zip")
            self.assertEqual(spec["detail_file"], f"{name}-motion16-2x.webp")
            self.assertEqual(spec["detail_pages"], Path(spec["detail_file"]).stem + "-pages.zip")
            self.assertNotIn("fallback_file", spec)
            atlas = self.library._decode(name, spec["file"], count)
            no_pages = ClipLibrary(self.library.root)
            no_pages.unavailable_pages.add(spec["detail_pages"])
            for index, image in enumerate(atlas):
                with self.subTest(clip=name, cell=index):
                    display = self.library.frame(name, index / 30)
                    self.assertEqual(display.info["lulu_frame"], (name, index))
                    self.assertEqual(display.tobytes(), image.tobytes())
                    token = name, index
                    detail = self.library.detail_frame(token)
                    self.assertEqual(detail.size, (384, 416))
                    self.assertEqual(detail.tobytes(), no_pages.detail_frame(token).tobytes())
                    if (name, index) not in (("feed-open", 0), ("feed-close", 41)):
                        self.assertEqual(display.tobytes(), detail.resize(display.size, Image.Resampling.LANCZOS).tobytes())

    def test_hand_jumps_are_smaller_in_each_production_phase(self):
        for name, (file, count) in BASELINE.items():
            old = self.library._decode(name, file, count)
            active = [self.library.frame(name, index / 30) for index in range(count)]
            with self.subTest(clip=name):
                old_peak = max(hand_jumps(old))
                new_peak = max(hand_jumps(active))
                self.assertLess(new_peak, old_peak * .70, (old_peak, new_peak))

        old_open = self.library._decode("feed-open", BASELINE["feed-open"][0], 48)
        active_open = [self.library.frame("feed-open", index / 30) for index in range(48)]
        # In motion.13 almost the entire last third of the approach is already
        # at the mouth. The new clip continues to deliver the fruit here.
        old_travel = hand_jumps(old_open[34:46])
        active_travel = hand_jumps(active_open[34:46])
        self.assertGreater(sum(active_travel), sum(old_travel) * 1.5)
        self.assertGreater(sum(value > .8 for value in active_travel), 8)

    def test_lips_occlude_the_last_wedge_without_leaving_rind_through_wipe(self):
        open_frames = [self.library.frame("feed-open", index / 30) for index in range(48)]
        eat = [self.library.frame("feed-eat", index / 30) for index in range(72)]
        close = [self.library.frame("feed-close", index / 30) for index in range(42)]
        self.assertLess(rind_pixels(open_frames[16]), 8)
        self.assertGreaterEqual(sum(rind_pixels(frame) > 20 for frame in open_frames[32:40]), 3)
        bite = [rind_pixels(eat[index]) for index in (0, 6, 7)]
        self.assertTrue(bite[0] > bite[1] > bite[2] >= 8, bite)
        # The bright lip and fur highlights account for a few isolated pixels
        # in the color probe. A remaining rind would exceed this background.
        self.assertLess(max(map(rind_pixels, eat[8:] + close[:30])), 8)

    def test_detail_has_one_contiguous_silhouette_at_desktop_scale(self):
        size = (round(192 * 1.965), round(208 * 1.965))
        for name, (_, count) in BASELINE.items():
            for index in range(count):
                frame = self.library.detail_frame((name, index))
                mask = color_key_image(frame.resize(size, Image.Resampling.LANCZOS)).getchannel("A")
                with self.subTest(clip=name, cell=index):
                    center = (round(size[0] / 2), round(size[1] / 2))
                    self.assertEqual(mask.getpixel(center), 255)
                    self.assertTrue(opaque_runs_are_connected(mask))

    def test_all_meal_cells_show_one_eye_per_side_and_the_tail_has_a_visible_mouth(self):
        # Include both the stationary eye positions and the full downward gaze
        # range, so the old eyes cannot leak above the new lids.
        for name, (_, count) in BASELINE.items():
            for index in range(count):
                with self.subTest(clip=name, cell=index):
                    frame = self.library.frame(name, index / 30)
                    self.assertEqual(dark_components(frame, (60, 42, 94, 83), 6), 1)
                    self.assertEqual(dark_components(frame, (96, 42, 136, 83), 6), 1)
                    mouth = dark_components(frame, (88, 88, 110, 113), 4)
                    if name == "feed-close":
                        self.assertEqual(mouth, 1)
                    else:
                        self.assertLessEqual(mouth, 1)

    def test_original_feeding_atlases_match_archival_hashes_and_active_art_is_unclipped(self):
        provenance = json.loads((ASSETS / "responsive-art-manifest.json").read_text(encoding="utf-8"))
        for name, spec in provenance["clips"].items():
            with self.subTest(clip=name):
                old = ASSETS / "clips" / f"{name}.webp"
                self.assertEqual(hashlib.sha256(old.read_bytes()).hexdigest(), spec["sha256"])
                # The original drawings remain archived; the filmed motion.18
                # sit and stand sequences have independently authored lengths.
                count = {"nest-enter": 30, "nest-wake": 43}.get(name, spec["frames"])
                self.assertEqual(self.library.count(name), count)
                for index in range(count):
                    box = self.library.frame(name, index / 30).getchannel("A").getbbox()
                    self.assertTrue(box and 0 < box[0] < box[2] < 192 and 0 < box[1] < box[3] < 208)

    def test_feeding_enters_and_exits_idle_and_each_stage_matches_its_neighbor(self):
        with Image.open(ASSETS / "idle/frame_001.png") as idle:
            reference = frame_pixels(idle.convert("RGBA"))
            high_idle = frame_pixels(idle.convert("RGBA").resize((384, 416), Image.Resampling.LANCZOS))
        self.assertEqual(frame_pixels(self.library.frame("feed-open", 0)), reference)
        self.assertEqual(frame_pixels(self.library.frame("feed-close", 100)), reference)
        self.assertEqual(frame_pixels(self.library.detail_frame(("feed-open", 0))), high_idle)
        self.assertEqual(frame_pixels(self.library.detail_frame(("feed-close", 41))), high_idle)
        for before, after in (("feed-open", "feed-eat"), ("feed-eat", "feed-close")):
            self.assertEqual(frame_pixels(self.library.frame(before, 100)),
                             frame_pixels(self.library.frame(after, 0)))
            last = self.library.count(before) - 1
            self.assertEqual(frame_pixels(self.library.detail_frame((before, last))),
                             frame_pixels(self.library.detail_frame((after, 0))))

    def test_player_uses_three_phases_and_varies_the_chewing_pose(self):
        paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob("frame_*.png"))}
        animator = SpriteAnimator(paths, 0)
        for age, name in ((0, "feed-open"), (1.6, "feed-eat"), (4.0, "feed-close")):
            self.assertEqual(animator._dense_frame("feed", age).info["lulu_frame"][0], name)
        mouths = {animator._dense_frame("feed", 2.34 + i / 30).crop((90, 89, 106, 103)).tobytes()
                  for i in range(33)}
        self.assertGreater(len(mouths), 25)
