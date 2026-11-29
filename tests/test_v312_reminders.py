from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lulu_pet.life_reminders import CALENDAR_KINDS, INTERVAL_KINDS, ReminderOptions, ReminderScheduler, ReminderSnapshot
from lulu_pet.preferences import load_preferences, save_preferences


MONDAY = datetime(2026, 11, 30, 11, 59, tzinfo=timezone.utc)


class ReminderCalendarTests(unittest.TestCase):
    def start(self, local=MONDAY, snapshot=None, **overrides):
        defaults = dict(water_enabled=False, toilet_enabled=False, meal_enabled=True)
        self.options = ReminderOptions(**(defaults | overrides))
        self.origin = local
        self.wall = local.timestamp()
        self.now = 0
        self.model = ReminderScheduler(0, self.wall, self.options, snapshot)

    def step(self, seconds, **flags):
        self.now += seconds
        return self.model.advance(self.now, self.wall+self.now, self.origin+timedelta(seconds=self.now), **flags)

    def walk(self, seconds, **flags):
        for _ in range(seconds//30):
            self.step(30, **flags)
        if seconds%30:
            self.step(seconds%30, **flags)

    def state(self, kind="meal"):
        snapshot = self.model.snapshot(self.now, self.wall+self.now)
        return getattr(snapshot, kind+"_calendar")

    def test_all_enabled_items_combine_and_have_independent_responses(self):
        self.start(water_enabled=True, water_minutes=1, toilet_enabled=True, toilet_minutes=1,
                   move_enabled=True, move_minutes=1, look_far_enabled=True, look_far_minutes=1,
                   work_end_enabled=True, work_end_minute=720)
        self.model.configure(self.options, 0, rest_minutes=1, rest_enabled=True)
        self.step(30)
        self.assertEqual(self.step(30), INTERVAL_KINDS + CALENDAR_KINDS)
        token = self.model.offer_token
        self.assertTrue(self.model.presented(60))
        self.assertTrue(self.model.respond("water", "later15", 61, token))
        self.assertTrue(self.model.respond("move", "done", 62, token))
        self.assertTrue(self.model.respond("meal", "skip", 63, token))
        self.assertFalse(self.model.respond("meal", "done", 64, token))
        self.assertEqual(self.model.pending, ("toilet", "rest", "look_far", "work_end"))
        self.assertEqual(self.model.next_due("water"), 961)
        self.assertEqual(self.model.next_due("move"), 122)
        self.assertEqual(self.state().state, "skipped")
        self.assertEqual(self.state("work_end").state, "shown")

    def test_game_defers_both_calendar_and_interval_until_the_whole_round_ends(self):
        self.start(look_far_enabled=True, look_far_minutes=1)
        self.step(30, game_active=True)
        self.assertIsNone(self.step(30, game_active=True))
        self.assertEqual(self.state().state, "game")
        self.walk(8*60, blocked=True, game_active=True)
        self.assertFalse(self.model.pending)
        self.assertEqual(self.step(1), ("look_far", "meal"))
        self.assertEqual(self.state().state, "offered")

    def test_game_that_outlasts_local_grace_cannot_replay_calendar(self):
        self.start()
        self.walk(11*60+1, blocked=True, game_active=True)
        self.assertEqual(self.state().state, "skipped")
        self.assertIsNone(self.step(1))
        self.assertFalse(self.model.pending)

    def test_transient_block_defers_and_merges_with_other_items_on_release(self):
        self.start(look_far_enabled=True, look_far_minutes=1)
        self.step(30)
        self.assertIsNone(self.step(30, blocked=True))
        self.assertEqual(self.state().state, "deferred")
        self.assertEqual(self.state().deadline, self.wall+660)
        self.walk(90, blocked=True)
        self.assertEqual(self.step(1), ("look_far", "meal"))
        self.assertTrue(self.model.presented(self.now))
        self.assertEqual(self.state().state, "shown")

    def test_transient_block_never_extends_deadline_or_crosses_midnight(self):
        self.start()
        self.walk(660, blocked=True)
        self.assertEqual(self.state().state, "deferred")
        self.assertIsNone(self.step(1))
        self.assertEqual(self.state().state, "skipped")

        self.start(MONDAY.replace(hour=23, minute=58), meal_minute=1439)
        self.walk(120, blocked=True)
        self.assertIsNone(self.step(1))
        self.assertEqual(self.state().state, "skipped")

    def test_unshown_offer_interrupted_by_manual_use_keeps_its_original_deadline(self):
        self.start()
        self.walk(60)
        original = self.state().deadline
        self.model.interrupt()
        self.assertEqual(self.state().state, "deferred")
        self.assertEqual(self.state().deadline, original)
        self.assertEqual(self.step(10), ("meal",))
        self.assertEqual(self.state().deadline, original)
        self.model.presented(self.now)
        self.model.interrupt()
        self.assertEqual(self.state().state, "shown")
        self.assertIsNone(self.step(1))

    def test_transient_defer_does_not_survive_unavailability_or_restarting_after_target(self):
        for condition in ("paused", "restart"):
            with self.subTest(condition=condition):
                self.start()
                self.walk(60, blocked=True)
                self.assertEqual(self.state().state, "deferred")
                if condition == "paused":
                    self.assertIsNone(self.step(1, paused=True))
                else:
                    snapshot = self.model.snapshot(self.now, self.wall+self.now)
                    self.start(MONDAY+timedelta(seconds=62), snapshot)
                    self.assertIsNone(self.step(0))
                self.assertEqual(self.state().state, "skipped")

    def test_lock_sleep_mute_and_closed_app_skip_the_scheduled_occurrence(self):
        for condition in ("lock", "sleep", "mute", "exit"):
            with self.subTest(condition=condition):
                self.start(MONDAY+timedelta(minutes=2) if condition == "exit" else MONDAY)
                if condition == "lock":
                    self.step(30, paused=True)
                    self.step(30, paused=True)
                elif condition == "sleep":
                    self.step(70)
                elif condition == "mute":
                    self.model.mute_until(self.wall+300)
                    self.walk(60)
                else:
                    self.step(0)
                self.assertEqual(self.state().state, "skipped")
                self.assertIsNone(self.step(1))
                self.assertFalse(self.model.pending)

    def test_dnd_ending_inside_target_minute_still_skips_that_occurrence(self):
        self.start()
        self.model.mute_until(self.wall+61)
        self.walk(59)
        self.assertIsNone(self.step(3))
        self.assertEqual(self.state().state, "skipped")

    def test_confirmed_snooze_is_saved_once_and_restarts_before_its_due_time(self):
        self.start()
        self.walk(60)
        self.assertTrue(self.model.presented(60))
        self.assertTrue(self.model.respond("meal", "later5", 61))
        saved = self.model.snapshot(61, self.wall+61)
        restored = ReminderSnapshot.from_dict(json.loads(json.dumps(asdict(saved))))
        self.start(MONDAY+timedelta(seconds=62), restored)
        self.walk(298)
        self.assertFalse(self.model.pending)
        self.assertEqual(self.step(1), ("meal",))
        self.assertFalse(self.model.snooze_available("meal"))
        self.assertFalse(self.model.respond("meal", "later5", self.now))
        self.assertTrue(self.model.respond("meal", "done", self.now))
        self.assertEqual(self.state().state, "done")

    def test_snoozes_crossing_midnight_expire_and_weekdays_are_independent(self):
        start = MONDAY.replace(hour=23, minute=57)
        self.start(start, meal_minute=1438, meal_days=(0,), work_end_enabled=True,
                   work_end_minute=1438, work_end_days=(1,))
        self.walk(60)
        self.assertEqual(self.model.pending, ("meal",))
        self.assertTrue(self.model.respond("meal", "later5", 61))
        self.assertEqual(self.state().state, "skipped")
        self.walk(121)
        self.assertEqual(self.model.calendar_remaining("meal", start+timedelta(seconds=self.now)), "今天不提醒")
        self.assertIsNone(self.state("work_end"))

    def test_independent_days_and_times_ignore_interval_work_hours(self):
        self.start(schedule_enabled=True, weekdays_only=True, start_minute=60, end_minute=120,
                   meal_days=(0,), work_end_enabled=True, work_end_minute=721, work_end_days=(0,))
        self.walk(60)
        self.assertEqual(self.model.pending, ("meal",))
        self.model.presented(60)
        self.model.respond("meal", "done", 62)
        self.walk(60)
        self.assertEqual(self.model.pending, ("work_end",))
        self.assertEqual(self.state().state, "done")

    def test_dst_repetition_and_rollback_do_not_duplicate_and_skipped_time_stays_skipped(self):
        daylight = timezone(timedelta(hours=-7))
        standard = timezone(timedelta(hours=-8))
        local = datetime(2026, 11, 1, 1, 29, 59, tzinfo=daylight)
        self.start(local, meal_minute=90)
        self.step(0)
        self.assertEqual(self.step(1), ("meal",))
        self.assertTrue(self.model.respond("meal", "done", 1))
        repeated = local.replace(minute=30, second=0, tzinfo=standard)
        self.assertIsNone(self.model.advance(3601, repeated.timestamp(), repeated))
        yesterday = repeated-timedelta(days=1)
        self.assertIsNone(self.model.advance(3602, yesterday.timestamp(), yesterday))
        self.assertEqual(self.state().state, "done")

        local = datetime(2026, 3, 8, 1, 59, 59, tzinfo=standard)
        self.start(local, meal_minute=150)
        self.step(0)
        after_jump = local.replace(hour=3, minute=0, second=0, tzinfo=daylight)
        self.assertIsNone(self.model.advance(1, after_jump.timestamp(), after_jump))
        self.assertEqual(self.state().state, "skipped")

    def test_old_preferences_round_trip_and_create_immutable_migration_backup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            previous = {
                "version": 3, "quiet_mode": True, "work_mode": True, "break_minutes": 50, "rest_minutes": 7,
                "life_reminders": {
                    "water_enabled": True, "toilet_enabled": False, "water_minutes": 60, "toilet_minutes": 60,
                    "schedule_enabled": True, "start_minute": 1140, "end_minute": 360, "weekdays_only": True,
                    "private_toilet": True, "standard_window": True, "display_size": "compact",
                    "display_position": "pet",
                },
                "reminder_state": {"saved_at": 1800000000, "mute_until": 1800000300},
            }
            old_bytes = json.dumps(previous).encode("utf-8")
            path.write_bytes(old_bytes)
            loaded = load_preferences(path)
            self.assertFalse(any(getattr(loaded.life_reminders, kind+"_enabled") for kind in ("look_far", "move", *CALENDAR_KINDS)))
            self.assertIsNone(loaded.reminder_state.meal_calendar)
            save_preferences(path, loaded)
            current = json.loads(path.read_text(encoding="utf-8"))
            for name, value in previous["reminder_state"].items():
                self.assertEqual(current["reminder_state"][name], value)
            for name, value in previous["life_reminders"].items():
                self.assertEqual(current["life_reminders"][name], value)
            self.assertEqual(load_preferences(path), loaded)
            backup = path.with_name("settings.before-v3.12-backup.json")
            self.assertEqual(backup.read_bytes(), old_bytes)
            save_preferences(path, replace(loaded, life_reminders=replace(loaded.life_reminders, move_enabled=True)))
            self.assertEqual(backup.read_bytes(), old_bytes)
