from dataclasses import replace
from pathlib import Path
import json
import random
import tempfile
import unittest

from lulu_pet.behavior_options import BehaviorOptions
from lulu_pet.action_director import ActionDirector, action_family
from lulu_pet.companion import Action
from lulu_pet.preferences import Preferences, PreferencesError, load_preferences, save_preferences


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class BehaviorOptionsTests(unittest.TestCase):
    def test_options_reject_invalid_or_conflicting_values(self):
        for values in ({"preferred": "unknown"}, {"less": "unknown"}, {"reduced_motion": 1},
                       {"preferred": "play", "less": "play"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                BehaviorOptions(**values)

    def test_old_profile_is_preserved_and_new_options_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            original = b'{"version":3,"life_reminders":{},"bond":{"pets":42}}'
            path.write_bytes(original)
            old = load_preferences(path)
            self.assertEqual(old.behavior, BehaviorOptions())
            wanted = replace(old, behavior=BehaviorOptions("tidy", "play", True))
            save_preferences(path, wanted)
            self.assertEqual(load_preferences(path), wanted)
            backup = path.with_name("settings.before-v3.5-backup.json")
            self.assertEqual(backup.read_bytes(), original)
            save_preferences(path, replace(wanted, behavior=BehaviorOptions()))
            self.assertEqual(backup.read_bytes(), original)
            self.assertEqual(load_preferences(path).bond.pets, 42)

    def test_invalid_saved_behavior_is_not_silently_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({"version": 3, "behavior": {"reduced_motion": "yes"}}))
            with self.assertRaises(PreferencesError):
                load_preferences(path)

    def test_family_rotation_avoids_equivalent_adjacent_stories(self):
        director = ActionDirector(ASSETS, rng=random.Random(42))
        previous = None
        for index in range(60):
            action = director.choose("story", index * 180, "pet")
            self.assertNotEqual(action_family(action), previous)
            previous = action_family(action)
            director.remember(action, index * 180)
        self.assertLessEqual(len(director.recent), 4)

    def test_preferences_change_weights_without_excluding_other_families(self):
        ordinary = ActionDirector(ASSETS, rng=random.Random(12))
        preferred = ActionDirector(ASSETS, rng=random.Random(12), options=BehaviorOptions("play", "tidy"))
        base = sum(action_family(ordinary.choose("story", i*100, "pet")) == "play" for i in range(500))
        changed = [action_family(preferred.choose("story", i*100, "pet")) for i in range(500)]
        self.assertGreater(changed.count("play"), base)
        self.assertIn("tidy", changed)

    def test_reduced_motion_does_not_offer_games_or_dances(self):
        director = ActionDirector(ASSETS, rng=random.Random(5), options=BehaviorOptions(reduced_motion=True))
        for index in range(100):
            action = director.choose("story", index*180, "dance")
            self.assertNotIn(action, {Action.INVITE_PLAY, Action.INVITE_DANCE, Action.BALANCE})
            director.remember(action, index*180)

    def test_work_choices_ignore_play_preference_and_clock_shift_keeps_cooldown(self):
        director = ActionDirector(ASSETS, rng=random.Random(2), options=BehaviorOptions("play", "calm"))
        for index in range(30):
            action = director.choose("work", index*90)
            self.assertIn(action, {Action.WORK_BREATHE, Action.WORK_NAP, Action.WORK_STRETCH})
            director.remember(action, index*90)
        before = dict(director.last_used)
        director.shift_clock(50)
        self.assertEqual(director.last_used, {key: value+50 for key, value in before.items()})
