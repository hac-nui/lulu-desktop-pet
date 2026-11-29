from dataclasses import replace
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch

from PIL import ImageTk

from lulu_pet.companion import Action, begin
from lulu_pet.displays import DesktopRegion, Display, Rect
from lulu_pet.motion_feel import MotionStyle
from lulu_pet.pet_window import PetWindow


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class RenderCacheTests(unittest.TestCase):
    def test_idle_cache_keeps_breathing_and_does_not_cache_a_transition(self):
        animator = self.window.animator
        animator.render(("idle", 0), 100, "none")
        frames = [animator.render(("idle", 0), 101 + i / 30, "none", calm=True) for i in range(180)]
        self.assertGreater(len({frame.tobytes() for frame in frames}), 6)
        self.assertLessEqual(len(animator.idle_cache), 48)
        self.assertTrue(any(frame.info.get("lulu_render") for frame in frames))
        transitional = animator.render(("gaze", 1), 107.1, "none", calm=True)
        self.assertNotIn("lulu_render", transitional.info)
        self.window.close()
        self.assertFalse(animator.idle_cache)

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.update_idletasks()
        display = Display("main", Rect(0, 0, 2560, 1440), Rect(0, 0, 2560, 1440), 1.5, True)
        self.window = PetWindow(self.root, ASSETS, display_provider=lambda: DesktopRegion((display,)))
        for job in (self.window.state_job, self.window.motion_job, self.window.frame_job):
            self.root.after_cancel(job)
        self.window.companion = replace(begin(self.window.companion, Action.PET, 100),
                                        touching_head=True, strokes=4)

    def tearDown(self):
        self.window.close()

    def show(self, now):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
            self.window._show_current_frame()
        return self.window.display_frame

    def pixels(self, photo):
        return ImageTk.getimage(photo).convert("RGBa").tobytes()

    def test_dense_cache_and_motion_frames_do_not_mutate_displayed_photos(self):
        first = self.show(100.7)
        pixels = self.pixels(first)
        next_frame = self.show(100.8)
        self.assertIsNot(first, next_frame)
        self.assertNotEqual(pixels, self.pixels(next_frame))
        self.window.companion = replace(self.window.companion, started_at=100.8)
        self.assertIs(first, self.show(101.5))
        self.window.companion = begin(self.window.companion, Action.TICKLE, 102)
        moving = self.show(102.3)
        before = self.pixels(moving)
        following = self.show(102.4)
        self.assertIsNot(moving, following)
        self.assertNotEqual(before, self.pixels(following))
        self.assertEqual(before, self.pixels(moving), "The next frame mutated the currently displayed photo")
        self.assertEqual(pixels, self.pixels(first), "Mutable painting changed an immutable cached photo")

    def test_pause_resume_preserves_dense_phase_and_cached_image(self):
        first = self.show(100.7)
        self.window.paused_var.set(True)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.7):
            self.window._toggle_paused()
        self.assertIs(first, self.show(110))
        self.window.paused_var.set(False)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=110.7):
            self.window._toggle_paused()
        self.assertIs(first, self.window.display_frame)
        self.assertIsNot(first, self.show(110.8))

    def test_resize_discards_old_cache_and_keeps_the_scaled_hit_mask(self):
        first = self.show(100.7)
        old_names = {str(entry[0]) for entry in self.window.photo_cache.values()}
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.7):
            self.window._apply_desktop_options(60, "main", True, False)
        self.root.update_idletasks()
        self.assertEqual(self.window.display_frame.width(), 173)
        self.assertEqual(self.window.animator.alpha.size, (173, 187))
        self.assertTrue(old_names.isdisjoint(str(entry[0]) for entry in self.window.photo_cache.values()))
        self.assertIsNot(first, self.window.display_frame)
        mask = self.window.animator.alpha
        for y in range(0, mask.height, 7):
            for x in range(0, mask.width, 7):
                self.assertEqual(self.window._opaque_at(x, y), mask.getpixel((x, y)) >= 48)
        self.assertFalse(self.window._opaque_at(-1, 0))
        self.assertFalse(self.window._opaque_at(mask.width, mask.height))
        self.window.companion = replace(self.window.companion, started_at=100.8)
        self.assertIs(self.window.display_frame, self.show(101.5))

    def test_dense_photo_cache_is_bounded_by_bytes_and_entries(self):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._apply_desktop_options(140, "main", True, False)
        for tick in range(24):
            self.show(100.6 + tick / 30)
        self.window.companion = begin(self.window.companion, Action.RELEASE, 102)
        for tick in range(24):
            self.show(102 + tick / 30)
        self.assertGreater(len(self.window.photo_cache), 0)
        self.assertLessEqual(len(self.window.photo_cache), 32)
        self.assertLessEqual(self.window.photo_cache_bytes, 24 * 1024 * 1024)
        self.assertEqual(self.window.photo_cache_bytes, sum(item[2] for item in self.window.photo_cache.values()))

    def test_leaning_dense_frames_still_use_the_motion_renderer(self):
        animator = self.window.animator
        animator.render(("petting", 0), 100.7, "pet", 0.7, motion=MotionStyle(lean=0.8))
        self.assertFalse(animator.raw_dense, "Stationary cache suppressed the remaining movement lean")

    def test_close_releases_both_image_caches_and_remains_idempotent(self):
        self.show(100.7)
        self.assertTrue(self.window.photo_cache)
        self.window.close()
        self.assertFalse(self.window.photo_cache)
        self.assertEqual(self.window.photo_cache_bytes, 0)
        self.assertIsNone(self.window.render_photo)
        self.assertIsNone(self.window.render_photo_back)
        self.assertIsNone(self.window.display_frame)
        self.window.close()
