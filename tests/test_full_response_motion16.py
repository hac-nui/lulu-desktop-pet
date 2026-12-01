"""Regression checks for the paged full response and its planted feet."""

from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.clip_library import ClipLibrary
from lulu_pet.companion import Action, Companion, DURATIONS, FEED_COOLDOWN, advance, feed


CLIPS = Path(__file__).resolve().parents[1] / "assets/lulu/clips"
FULL = "act-full"


class FullResponseMotion16Tests(unittest.TestCase):
    def test_full_film_pages_match_both_atlases_and_keep_original_endpoints(self):
        preferred = ClipLibrary(CLIPS)
        atlas = ClipLibrary(CLIPS)
        self.addCleanup(preferred.close)
        self.addCleanup(atlas.close)
        self.assertEqual(preferred.count(FULL), 54)
        self.assertEqual(preferred.fps, 30)
        spec = atlas.specs[FULL]
        self.assertEqual(spec["file"], "act-full-film-motion20.webp")
        self.assertEqual(spec["detail_file"], "act-full-film-motion20-2x.webp")
        pages = spec.pop("pages")
        detail_pages = spec.pop("detail_pages")
        self.assertEqual(pages, "act-full-film-motion20-pages.zip")
        self.assertEqual(detail_pages, "act-full-film-motion20-2x-pages.zip")

        with Image.open(CLIPS / "act-full.webp") as original:
            for index in range(54):
                age = index / preferred.fps
                actual = preferred.frame(FULL, age)
                self.assertIs(actual, preferred.pages[(pages, FULL, index)])
                token = (FULL, index)
                self.assertEqual(actual.info["lulu_frame"], token)
                self.assertEqual(actual.tobytes(), atlas.frame(FULL, age).tobytes())
                detail = preferred.detail_frame(token)
                self.assertIs(detail, preferred.pages[(detail_pages, FULL, index)])
                self.assertEqual(detail.info["lulu_frame"], token)
                self.assertEqual(detail.tobytes(), atlas.detail_frame(token).tobytes())
                if index in {0, 53}:
                    x, y = index % 8 * 192, index // 8 * 208
                    self.assertEqual(actual.tobytes(), original.crop((x, y, x + 192, y + 208)).tobytes())

    def test_opaque_feet_stay_planted_at_both_resolutions(self):
        clips = ClipLibrary(CLIPS)
        self.addCleanup(clips.close)
        # Short-paw film coverage can move each opaque edge by one base pixel
        # relative to the original pose. The contact row stays fixed.
        for scale in (1, 2):
            for index in range(clips.count(FULL)):
                with self.subTest(scale=scale, frame=index):
                    frame = (clips.frame(FULL, index / clips.fps) if scale == 1
                             else clips.detail_frame((FULL, index)))
                    band = frame.getchannel("A").crop((0, 177 * scale, 192 * scale, 208 * scale))
                    left, _, right, bottom = band.point(lambda a: 255 if a > 128 else 0).getbbox()
                    self.assertEqual(bottom, 10 * scale)
                    self.assertIn(left, range(56 * scale, 58 * scale + 1))
                    self.assertIn(right, range(132 * scale, 133 * scale + 1))

    def test_duplicate_refusal_does_not_restart_or_extend_the_meal_cooldown(self):
        meal = feed(Companion(), 100.0)
        meal_end = 100 + DURATIONS[Action.FEED]
        self.assertAlmostEqual(meal.feed_available_at - meal_end, FEED_COOLDOWN)
        finished = advance(meal, meal_end + 0.001)
        refused = feed(finished, meal_end + 0.01)
        self.assertEqual(refused.action, Action.FULL)
        self.assertEqual(DURATIONS[Action.FULL], 54 / 30)
        self.assertIs(feed(refused, refused.started_at + .1), refused)
        settled = advance(refused, refused.started_at + DURATIONS[Action.FULL] + .001)
        self.assertEqual(settled.action, Action.NONE)
        self.assertEqual(settled.feed_available_at, meal.feed_available_at)
        self.assertEqual(feed(settled, meal.feed_available_at - .001).action, Action.FULL)
        self.assertEqual(feed(settled, meal.feed_available_at).action, Action.FEED)
