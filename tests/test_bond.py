import json
from pathlib import Path
import tempfile
import unittest

from lulu_pet.bond import Bond, award
from lulu_pet.preferences import Preferences, load_preferences, save_preferences


class BondTests(unittest.TestCase):
    def test_preferences_are_earned_without_inactivity_decay(self):
        bond = Bond()
        for _ in range(9):
            bond = award(bond, "fetch")
        self.assertEqual(bond.favorite, "fetch")
        self.assertGreaterEqual(bond.level, 2)
        self.assertEqual(bond.games, 9)
        self.assertEqual(award(bond, "pet").games, 9)

    def test_milestones_use_interactions_not_visits_and_never_decrease(self):
        bond = Bond(visits=50, pets=1)
        self.assertEqual(bond.interactions, 1)
        self.assertEqual(bond.next_milestone, 2)
        self.assertEqual(Bond(pets=2).next_milestone, 8)
        self.assertEqual(Bond(pets=8).next_milestone, 20)
        self.assertIsNone(Bond(pets=20).next_milestone)
        self.assertEqual(Bond(visits=100, pets=20).interactions, 20)

    def test_ties_and_invalid_awards_are_deterministic(self):
        self.assertEqual(Bond(pets=3, highfives=3).favorite, "pet")
        with self.assertRaises(ValueError):
            award(Bond(), "unknown")

    def test_dance_and_work_preferences_accumulate_without_offline_decay(self):
        bond = award(award(Bond(pets=2), "dance"), "dance")
        bond = award(bond, "dance")
        self.assertEqual(bond.favorite, "dance")
        for _ in range(4):
            bond = award(bond, "work")
        self.assertEqual(bond.favorite, "work")
        self.assertEqual(bond.pets, 2)
        self.assertEqual(bond.dances, 3)
        self.assertGreaterEqual(bond.level, 2)

    def test_new_preferences_and_greeting_day_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            value = Preferences(bond=Bond(dances=4, work_sessions=5), last_greeting_day="2026-10-19")
            save_preferences(path, value)
            self.assertEqual(load_preferences(path), value)
            for day in ("2026-02-30", 123, "19/10/2026"):
                path.write_text(json.dumps({"version":3,"last_greeting_day":day}))
                with self.assertRaises(ValueError):
                    load_preferences(path)

    def test_bond_round_trips_and_old_settings_are_backed_up_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            original = b'{"version":1,"position":[30,40],"quiet_mode":true}'
            path.write_bytes(original)
            old = load_preferences(path)
            self.assertEqual(old.bond, Bond())
            new = Preferences(position=old.position, quiet_mode=True, bond=Bond(pets=6, games=3))
            save_preferences(path, new)
            self.assertEqual(load_preferences(path), new)
            self.assertEqual(path.with_name("settings.v1-backup.json").read_bytes(), original)
            save_preferences(path, Preferences(bond=Bond(highfives=8)))
            self.assertEqual(path.with_name("settings.v1-backup.json").read_bytes(), original)

    def test_bond_schema_rejects_boolean_and_negative_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            for count in (True, -1, "many", 1_000_001):
                path.write_text(json.dumps({"version":2,"bond":{"pets":count}}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_preferences(path)
