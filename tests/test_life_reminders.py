from dataclasses import replace
from datetime import datetime
import unittest

from lulu_pet.life_reminders import ReminderOptions, ReminderSnapshot, ReminderScheduler


class ReminderSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.wall = 1_800_000_000
        self.local = datetime(2026, 10, 23, 12, 0)
        self.scheduler = ReminderScheduler(0, self.wall, ReminderOptions())

    def advance_to(self, now, **kwargs):
        result = None
        start = self.scheduler.last_tick
        while start < now:
            start = min(now, start + 30)
            event = self.scheduler.advance(start, self.wall+start, self.local, **kwargs)
            if event:
                result = event
        return result

    def test_defaults_are_independent_and_do_not_require_work_mode(self):
        self.assertEqual(self.scheduler.next_due("water"), 3600)
        self.assertEqual(self.scheduler.next_due("toilet"), 5400)
        self.assertIsNone(self.scheduler.next_due("rest"))
        self.assertEqual(self.advance_to(3600), ("water",))
        self.assertEqual(self.scheduler.next_due("toilet"), 5400)

    def test_due_items_merge_but_each_response_is_independent(self):
        self.scheduler.configure(replace(ReminderOptions(), toilet_minutes=60), 0, rest_minutes=60, rest_enabled=True)
        self.assertEqual(self.advance_to(3600), ("water", "toilet", "rest"))
        self.assertTrue(self.scheduler.respond("water", "done", 3605))
        self.assertEqual(self.scheduler.pending, ("toilet", "rest"))
        self.assertEqual(self.scheduler.next_due("water"), 7205)
        self.assertTrue(self.scheduler.respond("toilet", "later", 3606))
        self.assertEqual(self.scheduler.next_due("toilet"), 4206)
        self.assertEqual(self.scheduler.pending, ("rest",))
        self.assertFalse(self.scheduler.respond("water", "done", 3607))

    def test_snooze_presets_keep_the_original_ten_minutes_and_add_five_and_fifteen(self):
        self.scheduler.configure(replace(ReminderOptions(), toilet_minutes=60), 0, rest_minutes=60, rest_enabled=True)
        self.advance_to(3600)
        self.assertTrue(self.scheduler.respond("water", "later5", 3605))
        self.assertEqual(self.scheduler.next_due("water"), 3905)
        self.assertTrue(self.scheduler.respond("toilet", "later15", 3606))
        self.assertEqual(self.scheduler.next_due("toilet"), 4506)
        self.assertTrue(self.scheduler.respond("rest", "later", 3607))
        self.assertEqual(self.scheduler.next_due("rest"), 4207)
        with self.assertRaises(ValueError):
            self.scheduler.respond("rest", "later1", 3608)

    def test_busy_postpones_display_not_deadlines(self):
        self.assertIsNone(self.advance_to(3630, blocked=True))
        self.assertEqual(self.scheduler.next_due("water"), 3600)
        self.assertEqual(self.advance_to(3633), ("water",))

    def test_timeout_does_not_immediately_repeat_or_claim_completion(self):
        self.advance_to(3600)
        self.scheduler.presented(3605)
        self.advance_to(3621)
        self.assertEqual(self.scheduler.pending, ())
        self.assertFalse(self.scheduler.respond("water", "done", 3622))
        self.assertEqual(self.scheduler.next_due("water"), 7200)
        self.assertIsNone(self.advance_to(3630))

    def test_global_cooldown_prevents_back_to_back_prompts(self):
        self.scheduler.configure(replace(ReminderOptions(), toilet_minutes=61), 0)
        self.advance_to(3600)
        self.scheduler.respond("water", "done", 3601)
        self.assertIsNone(self.advance_to(3660))
        self.assertEqual(self.advance_to(3721), ("toilet",))

    def test_pause_and_interval_edit_are_based_on_resume_not_old_pause_age(self):
        self.advance_to(100)
        self.advance_to(110, paused=True)
        self.advance_to(210, paused=True)
        self.scheduler.configure(replace(ReminderOptions(), water_minutes=75), 210)
        self.advance_to(310, paused=True)
        self.advance_to(311)
        self.assertEqual(self.scheduler.next_due("water"), 311+75*60)
        self.assertEqual(self.scheduler.next_due("toilet"), 5400+201)

    def test_sleep_gap_freezes_remaining_and_clears_stale_offer(self):
        self.advance_to(3600)
        before = self.scheduler.next_due("toilet")-3600
        self.assertIsNone(self.scheduler.advance(7200, self.wall+7200, self.local))
        self.assertEqual(self.scheduler.pending, ())
        self.assertEqual(self.scheduler.next_due("toilet")-7200, before)

    def test_restart_restores_remaining_without_catch_up_burst(self):
        self.advance_to(1000)
        snapshot = self.scheduler.snapshot(1000, self.wall+1000)
        restarted = ReminderScheduler(0, self.wall+10000, ReminderOptions(), snapshot)
        self.assertEqual(restarted.next_due("water"), 2600)
        self.assertIsNone(restarted.advance(1, self.wall+10001, self.local))

    def test_clock_rollback_resets_safely_and_keeps_finite_deadlines(self):
        snapshot = self.scheduler.snapshot(100, self.wall+100)
        restarted = ReminderScheduler(0, self.wall-3600, ReminderOptions(), snapshot)
        self.assertEqual(restarted.next_due("water"), 3600)

    def test_manual_done_only_resets_that_task(self):
        self.advance_to(120)
        self.scheduler.mark_done("water", 120)
        self.assertEqual(self.scheduler.next_due("water"), 3720)
        self.assertEqual(self.scheduler.next_due("toilet"), 5400)

    def test_dnd_expires_without_replaying_old_reminders(self):
        self.scheduler.mute_until(self.wall+4000)
        self.assertIsNone(self.advance_to(3990))
        self.assertIsNone(self.advance_to(4001))
        self.assertEqual(self.scheduler.next_due("water"), 7601)

    def test_dnd_today_ends_at_next_local_midnight(self):
        end = self.scheduler.mute_today(self.wall, self.local)
        self.assertEqual(end, self.wall+12*3600)

    def test_schedule_and_overnight_weekday_filter(self):
        options = ReminderOptions(schedule_enabled=True, start_minute=22*60, end_minute=6*60, weekdays_only=True)
        self.assertTrue(options.is_active(datetime(2026, 10, 24, 1)))
        self.assertFalse(options.is_active(datetime(2026, 10, 24, 23)))
        self.assertFalse(options.is_active(datetime(2026, 10, 23, 12)))

    def test_return_to_active_hours_starts_new_cycle(self):
        self.scheduler.configure(replace(ReminderOptions(), schedule_enabled=True), 0)
        self.scheduler.advance(1, self.wall+1, datetime(2026, 10, 23, 20))
        self.scheduler.advance(10000, self.wall+10000, datetime(2026, 10, 24, 9))
        self.assertEqual(self.scheduler.next_due("water"), 13600)
        self.assertEqual(self.scheduler.pending, ())

    def test_disabling_one_item_closes_only_its_pending_row(self):
        options = replace(ReminderOptions(), toilet_minutes=60)
        self.scheduler.configure(options, 0)
        self.advance_to(3600)
        self.scheduler.configure(replace(options, water_enabled=False), 3601)
        self.assertEqual(self.scheduler.pending, ("toilet",))
        self.assertIsNone(self.scheduler.next_due("water"))

    def test_snapshot_validation_rejects_invalid_values_and_defaults_old_data(self):
        self.assertEqual(ReminderSnapshot.from_dict(None), ReminderSnapshot())
        for value in (True, -1, float("nan"), "yesterday"):
            with self.assertRaises(ValueError):
                ReminderSnapshot.from_dict({"water_due": value})
        for value in (True, 0, 241, 1.5):
            with self.assertRaises(ValueError):
                ReminderOptions(water_minutes=value)

    def test_pending_offer_cannot_be_revived_after_display_timeout(self):
        self.advance_to(3600)
        self.assertFalse(self.scheduler.presented(3630))
        self.assertEqual(self.scheduler.pending, ())

    def test_same_settings_and_unmute_are_idempotent(self):
        self.advance_to(100)
        before, revision = self.scheduler.next_due("water"), self.scheduler.revision
        self.scheduler.configure(ReminderOptions(), 100)
        self.scheduler.mute_until(None)
        self.assertEqual(self.scheduler.next_due("water"), before)
        self.assertEqual(self.scheduler.revision, revision)

    def test_short_restart_deducts_only_elapsed_time_and_pause_snapshot_is_frozen(self):
        self.advance_to(100)
        snapshot = self.scheduler.snapshot(100, self.wall+100)
        restarted = ReminderScheduler(0, self.wall+110, ReminderOptions(), snapshot)
        self.assertEqual(restarted.next_due("water"), 3490)
        self.advance_to(110, paused=True)
        self.advance_to(210, paused=True)
        snapshot = self.scheduler.snapshot(210, self.wall+210)
        self.assertEqual(snapshot.water_due-snapshot.saved_at, 3490)

    def test_response_skip_does_not_touch_other_due_and_unknown_action_rejected(self):
        self.advance_to(3600)
        self.scheduler.respond("water", "skip", 3601)
        self.assertEqual(self.scheduler.next_due("water"), 7201)
        self.assertEqual(self.scheduler.next_due("toilet"), 5400)
        with self.assertRaises(ValueError):
            self.scheduler.respond("water", "other", 3602)
        self.assertFalse(self.scheduler.mark_done("unknown", 3602))

    def test_reenable_starts_new_interval_and_options_validate_all_fields(self):
        disabled = replace(ReminderOptions(), water_enabled=False)
        self.scheduler.configure(disabled, 100)
        self.assertIsNone(self.scheduler.remaining("water", 100))
        self.scheduler.configure(ReminderOptions(), 200)
        self.assertEqual(self.scheduler.remaining("water", 200), 3600)
        for options in ({"private_toilet": 1}, {"end_minute": -1}, {"weekdays_only": "yes"}):
            with self.assertRaises(ValueError):
                ReminderOptions.from_dict(options)
        for minutes in (True, -1, 181):
            with self.assertRaises(ValueError):
                self.scheduler.configure(ReminderOptions(), 0, rest_minutes=minutes)
        with self.assertRaises(ValueError):
            self.scheduler.configure(ReminderOptions(), 0, rest_enabled=1)
        with self.assertRaises(ValueError):
            self.scheduler.mute_until(float("inf"))

    def test_all_day_and_daytime_boundaries(self):
        options = ReminderOptions(schedule_enabled=True)
        self.assertTrue(options.is_active(datetime(2026, 10, 23, 9)))
        self.assertFalse(options.is_active(datetime(2026, 10, 23, 18)))
        self.assertTrue(replace(options, start_minute=0, end_minute=0).is_active(self.local))

    def test_wall_clock_change_does_not_extend_active_dnd(self):
        self.advance_to(30)
        self.scheduler.mute_until(self.wall+3630)
        self.scheduler.advance(60, self.wall-3540, self.local)
        self.assertEqual(self.scheduler.muted_until-(self.wall-3540), 3570)

    def test_restart_after_clock_rollback_keeps_bounded_dnd_remaining(self):
        self.scheduler.mute_until(self.wall+3700)
        snapshot = self.scheduler.snapshot(100, self.wall+100)
        restarted = ReminderScheduler(0, self.wall-3500, ReminderOptions(), snapshot)
        self.assertEqual(restarted.muted_until-(self.wall-3500), 3600)

    def test_restart_preserves_ten_minute_snooze_for_short_intervals(self):
        options = ReminderOptions(water_minutes=1, toilet_minutes=1)
        self.scheduler.configure(options, 0, rest_minutes=1, rest_enabled=True)
        self.advance_to(60)
        for kind in ("water", "toilet", "rest"):
            self.assertTrue(self.scheduler.respond(kind, "later", 61))
        snapshot = self.scheduler.snapshot(62, self.wall+62)
        short = ReminderScheduler(0, self.wall+67, options, snapshot, rest_minutes=1, rest_enabled=True)
        long = ReminderScheduler(0, self.wall+10000, options, snapshot, rest_minutes=1, rest_enabled=True)
        for kind in ("water", "toilet", "rest"):
            self.assertEqual(short.remaining(kind, 0), 594)
            self.assertEqual(long.remaining(kind, 0), 599)

    def test_restart_preserves_five_and_fifteen_minute_snooze_without_clamping(self):
        options = ReminderOptions(water_minutes=1, toilet_minutes=1)
        self.scheduler.configure(options, 0, rest_minutes=1, rest_enabled=True)
        self.advance_to(60)
        self.assertTrue(self.scheduler.respond("water", "later5", 61))
        self.assertTrue(self.scheduler.respond("toilet", "later15", 61))
        self.assertTrue(self.scheduler.respond("rest", "later", 61))
        snapshot = self.scheduler.snapshot(62, self.wall+62)
        short = ReminderScheduler(0, self.wall+67, options, snapshot, rest_minutes=1, rest_enabled=True)
        long = ReminderScheduler(0, self.wall+10000, options, snapshot, rest_minutes=1, rest_enabled=True)
        self.assertEqual(short.remaining("water", 0), 294)
        self.assertEqual(short.remaining("toilet", 0), 894)
        self.assertEqual(short.remaining("rest", 0), 594)
        self.assertEqual(long.remaining("water", 0), 299)
        self.assertEqual(long.remaining("toilet", 0), 899)
        self.assertEqual(long.remaining("rest", 0), 599)

    def test_restart_from_outside_hours_starts_a_fresh_cycle(self):
        options = ReminderOptions(water_minutes=1, toilet_minutes=1, schedule_enabled=True)
        self.scheduler.configure(options, 0)
        self.scheduler.advance(30, self.wall+30, datetime(2026, 10, 23, 20))
        saved = self.scheduler.snapshot(30, self.wall+30)
        restarted = ReminderScheduler(0, self.wall+10000, options, saved)
        self.assertEqual(restarted.remaining("water", 0), 60)
        self.assertEqual(restarted.remaining("toilet", 0), 60)
        self.assertIsNone(restarted.advance(1, self.wall+10001, datetime(2026, 10, 24, 9)))

    def test_pause_across_outside_hours_also_restarts_the_cycle(self):
        self.scheduler.configure(ReminderOptions(water_minutes=1, schedule_enabled=True), 0)
        self.scheduler.advance(10, self.wall+10, datetime(2026, 10, 23, 17, 59), paused=True)
        self.scheduler.advance(20, self.wall+20, datetime(2026, 10, 23, 20), paused=True)
        self.scheduler.advance(30, self.wall+30, datetime(2026, 10, 24, 9))
        self.assertEqual(self.scheduler.remaining("water", 30), 60)
