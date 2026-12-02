import hashlib
import json
from pathlib import Path
import re
import unittest

from PIL import Image, ImageChops

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.desktop_image import color_key_image


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"
CLIPS = {
    "feed-open": 48,
    "feed-eat": 72,
    "feed-close": 42,
    "act-full": 54,
    "act-tickle": 66,
    "act-belly_guard": 36,
    "act-belly_peek": 27,
}
NEUTRAL = {("feed-open", 0), ("feed-close", 41), ("act-full", 0), ("act-full", 53),
           ("act-tickle", 0), ("act-tickle", 65), ("act-belly_guard", 0), ("act-belly_peek", 26)}


def frame_pixels(image):
    return image.convert("RGBa").tobytes()


def arm_silhouette_peak(frames):
    masks = [frame.getchannel("A").crop((34, 112, 158, 161))
             .point(lambda alpha: 255 if alpha >= 96 else 0) for frame in frames]
    return max(ImageChops.difference(a, b).histogram()[255] for a, b in zip(masks, masks[1:]))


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

    def test_filmed_actions_use_lossless_pages_with_matching_atlas_fallback(self):
        for name, count in CLIPS.items():
            spec = self.library.specs[name]
            self.assertEqual(spec["pages"], Path(spec["file"]).stem + "-pages.zip")
            self.assertEqual(spec["detail_pages"], Path(spec["detail_file"]).stem + "-pages.zip")
            self.assertEqual(spec["frames"], count)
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
                    if (name, index) not in NEUTRAL:
                        self.assertEqual(display.tobytes(), detail.resize(display.size, Image.Resampling.LANCZOS).tobytes())

    def test_shoulders_and_legs_move_through_the_meal_and_tickle(self):
        for name in ("feed-eat", "act-tickle", "act-belly_guard", "act-full"):
            frames = [self.library.frame(name, index / 30) for index in range(CLIPS[name])]
            for box in ((34, 106, 74, 144), (117, 106, 158, 144), (57, 158, 139, 186)):
                with self.subTest(clip=name, box=box):
                    self.assertGreater(len({frame_pixels(frame.crop(box)) for frame in frames}), len(frames) / 2)

    def test_largest_arm_outline_change_stays_within_the_full_body_reference(self):
        approved = [self.library.frame("act-hat", index / 30) for index in range(self.library.count("act-hat"))]
        threshold = arm_silhouette_peak(approved)
        for name, count in CLIPS.items():
            with self.subTest(clip=name):
                frames = [self.library.frame(name, index / 30) for index in range(count)]
                self.assertLessEqual(arm_silhouette_peak(frames), threshold)

    def test_detail_has_one_contiguous_silhouette_at_desktop_scale(self):
        size = (round(192 * 1.965), round(208 * 1.965))
        for name, count in CLIPS.items():
            for index in range(count):
                frame = self.library.detail_frame((name, index))
                mask = color_key_image(frame.resize(size, Image.Resampling.LANCZOS)).getchannel("A")
                with self.subTest(clip=name, cell=index):
                    center = (round(size[0] / 2), round(size[1] / 2))
                    self.assertEqual(mask.getpixel(center), 255)
                    self.assertTrue(opaque_runs_are_connected(mask))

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

    def test_filmed_actions_join_at_neutral_and_share_the_exact_stage_boundary_pose(self):
        with Image.open(ASSETS / "idle/frame_001.png") as idle:
            reference = frame_pixels(idle.convert("RGBA"))
            high_idle = frame_pixels(idle.convert("RGBA").resize((384, 416), Image.Resampling.LANCZOS))
        for name, index in sorted(NEUTRAL):
            with self.subTest(clip=name, index=index):
                self.assertEqual(frame_pixels(self.library.frame(name, index / 30)), reference)
                expected = high_idle
                if name.startswith("feed-") or name == "act-full":
                    with Image.open(ASSETS / "daily-detail/idle-frame_001.png") as canonical:
                        expected = frame_pixels(canonical)
                self.assertEqual(frame_pixels(self.library.detail_frame((name, index))), expected)
        for before, after in (("feed-open", "feed-eat"), ("feed-eat", "feed-close"),
                              ("act-belly_guard", "act-belly_peek")):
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

    def test_repeated_tickle_and_guard_share_the_low_pose(self):
        tickle, guard = ("act-tickle", 53), ("act-belly_guard", 9)
        self.assertEqual(frame_pixels(self.library.frame(tickle[0], tickle[1] / 30)),
                         frame_pixels(self.library.frame(guard[0], guard[1] / 30)))
        self.assertEqual(frame_pixels(self.library.detail_frame(tickle)),
                         frame_pixels(self.library.detail_frame(guard)))
