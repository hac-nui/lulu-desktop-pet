from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import patch

from PIL import ImageChops

from lulu_pet.companion import Action
from lulu_pet.displays import DesktopRegion, Display, Rect
from lulu_pet.pet_window import PetWindow


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class TouchWindowTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        display = Display("main", Rect(0, 0, 2560, 1440), Rect(0, 0, 2560, 1440), 1, True)
        self.window = PetWindow(self.root, ASSETS, display_provider=lambda: DesktopRegion((display,)))
        self.root.deiconify()
        self.root.update_idletasks()
        for job in (self.window.frame_job, self.window.state_job, self.window.motion_job):
            self.root.after_cancel(job)

    def tearDown(self):
        self.window.close()

    def event(self, x, y):
        return SimpleNamespace(x_root=round(self.window.label.winfo_rootx() + x * self.window.render_scale),
                               y_root=round(self.window.label.winfo_rooty() + y * self.window.render_scale))

    def test_touch_follows_either_side_in_scaled_real_window_without_moving_it(self):
        for percent in (60, 100, 140):
            with patch("lulu_pet.pet_window.time.monotonic", return_value=90):
                self.window._apply_desktop_options(percent, "main", True, False)
            self.root.update_idletasks()
            origin = (self.root.winfo_x(), self.root.winfo_y())
            for x, sign in ((60, -1), (130, 1)):
                self.window.companion = replace(self.window.companion, head_clicks=())
                with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
                    self.window._on_press(self.event(x, 75))
                for tick in range(1, 16):
                    with patch("lulu_pet.pet_window.time.monotonic", return_value=100 + tick / 30):
                        self.window._show_current_frame()
                self.assertGreater(self.window.touch_feel.offset * sign, 0)
                self.assertFalse(self.window.drag_active)
                self.assertEqual((self.root.winfo_x(), self.root.winfo_y()), origin)
                with patch("lulu_pet.pet_window.time.monotonic", return_value=101):
                    self.window._on_release(self.event(x, 75))

    def test_fast_small_strokes_protect_the_hat_but_do_not_start_a_drag(self):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._on_press(self.event(80, 75))
        for tick, x in enumerate((90, 80, 90, 80), 1):
            with patch("lulu_pet.pet_window.time.monotonic", return_value=100 + tick * 0.05):
                self.window._on_drag(self.event(x, 75))
        self.assertEqual(self.window.companion.action, Action.PROTECT)
        self.assertFalse(self.window.drag_active)
        self.assertIsNone(self.window.touch_feel.pointer)

    def test_larger_head_movement_still_transfers_to_drag(self):
        press = self.event(80, 75)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._on_press(press)
        moved = SimpleNamespace(x_root=press.x_root - 60, y_root=press.y_root - 25)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.2):
            self.window._on_drag(moved)
        self.assertTrue(self.window.drag_active)
        self.assertIsNone(self.window.touch_feel.pointer)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.3):
            self.window._on_release(moved)
        self.assertIsNone(self.window.label.grab_current())

    def test_head_warp_never_mirrors_the_pouch_or_moves_the_feet(self):
        animator = self.window.animator
        left = animator.render(("petting", 3), 1, "pet", 0.8, head_offset=-3)
        right = animator.render(("petting", 3), 1, "pet", 0.8, head_offset=3)
        self.assertIsNotNone(ImageChops.difference(left.convert("RGBa"), right.convert("RGBa")).getbbox())
        self.assertEqual(left.crop((0, 150, 192, 208)).tobytes(), right.crop((0, 150, 192, 208)).tobytes())
