from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from lulu_pet.preferences import Preferences, PreferencesError, load_preferences, save_preferences
from lulu_pet.life_reminders import ReminderOptions, ReminderSnapshot


class ReminderPreferencesTests(unittest.TestCase):
    def test_v33_profile_has_safe_defaults_and_exclusive_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"settings.json"
            original = b'{"version":3,"rest_minutes":5,"interaction_frequency":"lively","bond":{"pets":42,"dances":8}}'
            path.write_bytes(original)
            loaded = load_preferences(path)
            self.assertEqual(loaded.life_reminders, ReminderOptions())
            self.assertEqual(loaded.reminder_state, ReminderSnapshot())
            save_preferences(path, loaded)
            self.assertEqual(path.with_name("settings.before-v3.4-backup.json").read_bytes(), original)
            save_preferences(path, replace(loaded, life_reminders=replace(loaded.life_reminders, private_toilet=True)))
            self.assertEqual(path.with_name("settings.before-v3.4-backup.json").read_bytes(), original)
            self.assertEqual(load_preferences(path).bond, loaded.bond)
            self.assertEqual(load_preferences(path).rest_minutes, 5)

    def test_display_presets_round_trip_and_old_profile_gets_exclusive_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"settings.json"
            original = b'{"version":3,"life_reminders":{"water_minutes":45},"behavior":{"speech_enabled":false}}'
            path.write_bytes(original)
            loaded = load_preferences(path)
            self.assertEqual(loaded.life_reminders.display_size, "prominent")
            self.assertEqual(loaded.life_reminders.display_position, "top_center")
            updated = replace(loaded, life_reminders=replace(loaded.life_reminders,
                                                             display_size="large", display_position="top_right"))
            save_preferences(path, updated)
            self.assertEqual(path.with_name("settings.before-v3.10-backup.json").read_bytes(), original)
            self.assertEqual(load_preferences(path).life_reminders.display_size, "large")
            self.assertEqual(load_preferences(path).life_reminders.display_position, "top_right")
            for name, value in (("display_size", "huge"), ("display_position", "floating")):
                path.write_text(json.dumps({"version": 3, "life_reminders": {name: value}}))
                with self.assertRaises(PreferencesError):
                    load_preferences(path)

    def test_options_and_next_deadlines_round_trip_without_health_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"settings.json"
            options = ReminderOptions(water_minutes=45, toilet_enabled=False, private_toilet=True,
                                      schedule_enabled=True, start_minute=1320, end_minute=360, weekdays_only=True)
            state = ReminderSnapshot(water_due=1800000060, saved_at=1800000000, mute_until=1800000600)
            value = replace(Preferences(), life_reminders=options, reminder_state=state)
            save_preferences(path, value)
            self.assertEqual(load_preferences(path), value)
            data = json.loads(path.read_text())
            self.assertEqual(set(data["reminder_state"]), {"water_due", "toilet_due", "rest_due", "saved_at", "mute_until"})

    def test_malformed_options_or_timestamps_are_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"settings.json"
            for patch in ({"life_reminders": []}, {"life_reminders": {"water_enabled": 1}},
                          {"life_reminders": {"toilet_minutes": 0}}, {"life_reminders": {"start_minute": 1440}},
                          {"reminder_state": {"water_due": True}}, {"reminder_state": "tomorrow"}):
                path.write_text(json.dumps({"version": 3, **patch}))
                with self.assertRaises(PreferencesError):
                    load_preferences(path)
