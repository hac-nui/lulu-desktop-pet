import tkinter as tk
import unittest
from unittest.mock import Mock
from dataclasses import replace
from pathlib import Path
import tempfile

from lulu_pet.displays import Display, DesktopRegion, Rect
from lulu_pet.settings_window import SettingsWindow
from lulu_pet.preferences import load_preferences, save_preferences, PreferencesError


class RestSettingsTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        area = Rect(0, 0, 1280, 800)
        region = DesktopRegion((Display("main", area, area, 1, True),))
        self.desktop, self.rest = Mock(), Mock()
        self.settings = SettingsWindow(self.root, region, 100, "main", True, False,
                                       self.desktop, break_minutes=50, rest_minutes=2,
                                       on_rest_settings=self.rest)

    def tearDown(self):
        self.root.destroy()

    def test_custom_duration_applies_once_without_resetting_desktop(self):
        self.settings.break_var.set("75")
        self.settings.rest_var.set("5")
        self.settings.apply()
        self.settings.apply()
        self.rest.assert_called_once_with(75, 5)
        self.desktop.assert_not_called()

    def test_invalid_input_does_not_partially_apply_other_changes(self):
        self.settings.size_var.set(80)
        for interval, duration in (("abc", "2"), ("181", "2"), ("50", "0"), ("1.5", "3")):
            self.settings.break_var.set(interval)
            self.settings.rest_var.set(duration)
            self.settings.apply()
            self.assertTrue(self.settings.error_var.get())
        self.rest.assert_not_called()
        self.desktop.assert_not_called()

    def test_zero_interval_disables_reminders_but_keeps_rest_duration(self):
        self.settings.break_var.set("0")
        self.settings.apply()
        self.rest.assert_called_once_with(0, 2)


class RestPreferencesTests(unittest.TestCase):
    def test_existing_profile_is_backed_up_and_familiarity_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            original = b'{"version":3,"interaction_frequency":"lively","bond":{"pets":42},"break_minutes":25}'
            path.write_bytes(original)
            old = load_preferences(path)
            updated = replace(old, rest_minutes=5, break_minutes=75)
            save_preferences(path, updated)
            self.assertEqual(load_preferences(path), updated)
            self.assertEqual(load_preferences(path).bond.pets, 42)
            self.assertEqual(path.with_name("settings.before-v3.3-backup.json").read_bytes(), original)
            save_preferences(path, replace(updated, rest_minutes=3))
            self.assertEqual(path.with_name("settings.before-v3.3-backup.json").read_bytes(), original)

    def test_invalid_rest_duration_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            for value in ("true", "0", "31", '"2"', "1.5"):
                path.write_text('{"version":3,"rest_minutes":' + value + '}')
                with self.assertRaises(PreferencesError):
                    load_preferences(path)
