from pathlib import Path
import ctypes
import os
import sys
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from lulu_pet.movement import Point
from lulu_pet.nest_window import NestWindow
from lulu_pet.window_styles import TRANSPARENT, NOACTIVATE, extended_style, set_passthrough
from window_test_support import overlay_input_style


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class NestWindowTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Win32 window ownership")
    def test_foreign_window_is_rejected_before_any_style_write(self):
        with patch("lulu_pet.window_styles.ctypes.WinDLL") as library:
            user = library.return_value
            user.GetAncestor.return_value = 123
            user.GetWindowThreadProcessId.side_effect = lambda handle, pid: setattr(pid._obj, "value", os.getpid() + 1)
            with self.assertRaises(OSError):
                set_passthrough(Mock(), True)
            user.SetWindowLongPtrW.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Win32 window styles")
    def test_style_write_error_is_reported_instead_of_claiming_passthrough(self):
        def fail(*args):
            ctypes.set_last_error(5)
            return 0
        with patch("lulu_pet.window_styles._native", return_value=(Mock(), 1, Mock(return_value=0), Mock(side_effect=fail))):
            with self.assertRaises(OSError):
                set_passthrough(SimpleNamespace(), True)

    @unittest.skipUnless(sys.platform == "win32", "Win32 window styles")
    def test_actual_native_click_through_style_can_be_enabled_and_restored(self):
        root = tk.Tk()
        root.wm_attributes("-transparentcolor", "#f7fbff")
        root.update()
        try:
            original = extended_style(root)
            set_passthrough(root, True)
            self.assertEqual(extended_style(root) & (TRANSPARENT | NOACTIVATE), TRANSPARENT | NOACTIVATE)
            set_passthrough(root, False)
            self.assertEqual(extended_style(root), original)
        finally:
            root.destroy()

    def test_cushion_resizes_hides_and_closes_without_an_interactive_window(self):
        root = tk.Tk()
        root.update()
        nest = NestWindow(root, ASSETS / "nest/cushion.png", "#f7fbff")
        try:
            nest.show(Point(300, 300), 1)
            self.assertTrue(nest.visible)
            self.assertTrue(overlay_input_style(nest.window) & TRANSPARENT)
            nest.show(Point(300, 300), 0.6)
            self.assertEqual(nest.image.width(), 96)
            nest.hide()
            self.assertFalse(nest.visible)
            nest.close()
            nest.close()
        finally:
            nest.close()
            root.destroy()
