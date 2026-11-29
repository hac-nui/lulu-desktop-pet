from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from lulu_pet.preferences import Preferences, PreferencesError, load_preferences, save_preferences


class PreferencesV3Tests(unittest.TestCase):
    def test_new_options_round_trip_without_losing_old_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"settings.json"
            value=replace(Preferences(),size_percent=75,preferred_display="left",confine_screen=False,allow_throw=True)
            save_preferences(path,value)
            self.assertEqual(load_preferences(path),value)
            self.assertEqual(json.loads(path.read_text())["version"],3)

    def test_v2_defaults_are_safe_and_first_upgrade_is_backed_up(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"settings.json"
            original=b'{"version":2,"quiet_mode":true,"bond":{"pets":8}}'
            path.write_bytes(original)
            old=load_preferences(path)
            self.assertFalse(old.allow_throw)
            self.assertEqual(old.size_percent,100)
            save_preferences(path,old)
            self.assertEqual(path.with_name("settings.v2-backup.json").read_bytes(),original)
            save_preferences(path,old)
            self.assertEqual(path.with_name("settings.v2-backup.json").read_bytes(),original)

    def test_invalid_size_screen_and_throw_options_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"settings.json"
            for values in ({"size_percent":True},{"size_percent":59},{"size_percent":141},
                           {"preferred_display":12},{"confine_screen":"true"},{"allow_throw":1}):
                path.write_text(json.dumps({"version":3,**values}))
                with self.assertRaises(PreferencesError):load_preferences(path)
