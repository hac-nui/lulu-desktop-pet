from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import patch

from lulu_pet.companion import Action, feed
from lulu_pet.pet_window import PetWindow


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class HatWindowTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.window = PetWindow(self.root, ASSETS)
        self.root.deiconify()
        self.root.update_idletasks()
        for job in (self.window.state_job, self.window.motion_job, self.window.frame_job):
            self.root.after_cancel(job)

    def tearDown(self):
        self.window.close()

    def point(self, x, y):
        return SimpleNamespace(x_root=round(self.window.label.winfo_rootx() + x * self.window.render_scale),
                               y_root=round(self.window.label.winfo_rooty() + y * self.window.render_scale))

    def test_single_cap_click_protects_and_head_click_still_pets(self):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._on_press(self.point(96, 30))
            self.window._on_release(self.point(96, 30))
        self.assertEqual(self.window.companion.action, Action.CAP_GUARD)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=103):
            self.window._on_press(self.point(96, 65))
        self.assertEqual(self.window.companion.action, Action.PET)

    def test_cap_is_still_draggable_and_does_not_emit_a_queued_poke(self):
        point = self.point(96, 30)
        old = self.root.winfo_x(), self.root.winfo_y()
        moved = SimpleNamespace(x_root=point.x_root - 60, y_root=point.y_root - 20)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._on_press(point)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.2):
            self.window._on_drag(moved)
            self.window._on_release(moved)
        self.root.update_idletasks()
        self.assertNotEqual((self.root.winfo_x(), self.root.winfo_y()), old)
        self.assertNotEqual(self.window.companion.action, Action.CAP_GUARD)
        self.assertIsNone(self.window.label.grab_current())

    def test_balance_menu_and_cap_click_do_not_interrupt_a_meal(self):
        self.window.companion = feed(self.window.companion, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100.2):
            self.window._balance_from_menu()
            self.window._on_press(self.point(96, 30))
            self.window._on_release(self.point(96, 30))
        self.assertEqual(self.window.companion.action, Action.FEED)
        self.assertEqual(self.window.companion.started_at, 100)
