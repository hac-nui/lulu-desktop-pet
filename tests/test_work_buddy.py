from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from lulu_pet.companion import Action
from lulu_pet.pet_state import PetMood, PetState, advance_emotion, should_start_chase
from lulu_pet.preferences import Preferences, PreferencesError, load_preferences, save_preferences
from lulu_pet.work_buddy import WorkBuddy


class WorkBuddyTests(unittest.TestCase):
    def test_defaults_have_no_reminder_and_low_frequency_distinct_actions(self):
        buddy = WorkBuddy.new(100)
        self.assertIsNone(buddy.next_break_at)
        buddy, action = buddy.advance(164, True)
        self.assertIsNone(action)
        actions = []
        for now in (165, 240, 315):
            buddy, action = buddy.advance(now, True)
            actions.append(action)
        self.assertEqual(actions, [Action.WORK_BREATHE, Action.WORK_NAP, Action.WORK_STRETCH])

    def test_busy_or_quiet_defers_reminder_without_stacking(self):
        buddy = WorkBuddy.new(0, 25)
        blocked, action = buddy.advance(7200, False)
        self.assertEqual(blocked, buddy)
        self.assertIsNone(action)
        buddy, action = blocked.advance(7200, True)
        self.assertEqual(action, Action.BREAK_STRETCH)
        self.assertEqual(buddy.next_break_at, 8700)
        buddy, action = buddy.advance(7201, True)
        self.assertIsNone(action)

    def test_manual_interaction_and_pause_delay_habits(self):
        buddy = WorkBuddy.new(0, 50).postpone(100)
        self.assertEqual(buddy.next_action_at, 145)
        shifted = buddy.shift_clock(200)
        self.assertEqual(shifted.next_break_at, 3200)
        self.assertEqual(shifted.next_action_at, 345)

    def test_work_mode_never_escalates_neglect_or_autochases(self):
        state = replace(PetState.new(0), work_mode=True)
        self.assertEqual(advance_emotion(state, 100000).mood, PetMood.IDLE)
        self.assertFalse(should_start_chase(replace(state, mood=PetMood.ANGRY), 100000))

    def test_work_preferences_round_trip_and_old_v2_is_compatible(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text('{"version":2,"quiet_mode":true,"bond":{"pets":4}}', encoding="utf-8")
            old = load_preferences(path)
            self.assertFalse(old.work_mode)
            self.assertEqual(old.break_minutes, 0)
            upgraded = replace(old, work_mode=True, break_minutes=25)
            save_preferences(path, upgraded)
            self.assertEqual(load_preferences(path), upgraded)
            for data in ({"work_mode":"true"}, {"break_minutes":True}, {"break_minutes":181}):
                path.write_text(json.dumps({"version":2, **data}), encoding="utf-8")
                with self.assertRaises(PreferencesError):
                    load_preferences(path)
