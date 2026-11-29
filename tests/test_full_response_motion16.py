"""Regression checks for the paged full response and its planted feet."""

from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.clip_library import ClipLibrary
from lulu_pet.companion import Action, Companion, DURATIONS, FEED_COOLDOWN, advance, feed


CLIPS = Path(__file__).resolve().parents[1] / "assets/lulu/clips"
FULL = "act-full"


class FullResponseMotion16Tests(unittest.TestCase):
    def test_preferred_pages_equal_new_atlas_and_preserve_original_endpoints(self):
        preferred = ClipLibrary(CLIPS)
        atlas = ClipLibrary(CLIPS)
        spec = atlas.specs[FULL]
        pages = spec.pop("pages")
        self.assertEqual(preferred.count(FULL), 54)
        self.assertEqual(preferred.fps, 30)
        self.assertEqual(spec["file"], "act-full-motion16.webp")
        self.assertEqual(pages, "act-full-motion16-pages.zip")

        with Image.open(CLIPS / "act-full.webp") as original:
            for index in range(54):
                age = index / preferred.fps
                actual = preferred.frame(FULL, age)
                self.assertIs(actual, preferred.pages[(pages, FULL, index)])
                self.assertEqual(actual.info["lulu_frame"], (FULL, index))
                self.assertEqual(actual.tobytes(), atlas.frame(FULL, age).tobytes())
                if index in {0, 53}:
                    x, y = index % 8 * 192, index // 8 * 208
                    self.assertEqual(actual.tobytes(), original.crop((x, y, x + 192, y + 208)).tobytes())

    def test_opaque_feet_remain_on_the_same_row_and_keep_their_horizontal_extent(self):
        clips = ClipLibrary(CLIPS)
        bounds = []
        for index in range(54):
            foot_band = clips.frame(FULL, index / clips.fps).getchannel("A").crop((0, 177, 192, 208))
            bounds.append(foot_band.point(lambda alpha: 255 if alpha > 128 else 0).getbbox())
        self.assertEqual({(left, right, bottom) for left, _, right, bottom in bounds}, {(57, 132, 10)})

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
