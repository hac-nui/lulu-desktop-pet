from dataclasses import replace
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, Companion
from lulu_pet.life_controller import LifeReminderController
from lulu_pet.life_reminders import ReminderOptions
from lulu_pet.session_presence import SessionPresence


class LifeControllerTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown
    event = desktop_tests.DesktopWindowV3Tests.event

    def prepare(self):
        self.wall = 1800000000
        if getattr(self.window, "life", None):
            self.window.life.close()
        self.window.preferences = replace(self.window.preferences, life_reminders=ReminderOptions(water_minutes=1, toilet_minutes=1))
        self.window.companion = Companion.new(0)
        self.window.life = LifeReminderController(self.window, 0, self.wall, SessionPresence(lambda: True))
        return self.window.life

    def tick(self, at):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=at), patch("lulu_pet.life_controller.time.monotonic", return_value=at):
            self.window.life.tick(at, self.wall+at, datetime(2026, 10, 23, 12))
        self.root.update_idletasks()

    def offer(self):
        life = self.prepare()
        self.tick(30)
        self.tick(60)
        self.tick(62)
        return life

    def test_one_combined_window_and_independent_buttons(self):
        life = self.offer()
        self.assertTrue(life.prompt.visible)
        self.assertEqual(life.model.pending, ("water", "toilet"))
        with patch("lulu_pet.life_controller.time.monotonic", return_value=62.1):
            life.prompt.buttons["water", "done"].invoke()
        self.assertEqual(life.model.pending, ("toilet",))
        self.assertEqual(life.model.next_due("water"), 122.1)
        self.assertIsNone(self.window.rest_window)

    def test_standard_prompt_uses_the_same_scheduler_and_close_is_skip(self):
        life = self.prepare()
        life.model.configure(replace(life.model.options, standard_window=True), 0)
        self.tick(30)
        self.tick(60)
        self.tick(62)
        self.assertTrue(life.prompt.standard)
        before = self.window.bond
        with patch("lulu_pet.life_controller.time.monotonic", return_value=63):
            life.prompt.dismiss()
        self.assertEqual(life.model.pending, ())
        self.assertFalse(life.away)
        self.assertEqual(self.window.bond, before)
        self.assertEqual(life.model.next_due("water"), 123)
        self.assertEqual(life.model.next_due("toilet"), 123)

    def test_manual_touch_cancels_offer_without_resetting_upcoming_cycles(self):
        life = self.offer()
        due = life.model.next_due("water")
        with patch("lulu_pet.pet_window.time.monotonic", return_value=62.2):
            self.window._on_press(self.event(96, 75))
            self.window._on_release(self.event(96, 75))
        self.assertFalse(life.prompt.visible)
        self.assertFalse(life.model.pending)
        self.assertEqual(life.model.next_due("water"), due)

    def test_quiet_and_lock_pause_and_hide_prompt(self):
        life = self.offer()
        self.window.state = replace(self.window.state, quiet_mode=True)
        self.tick(63)
        self.assertFalse(life.prompt.visible)
        before = life.model.remaining("water", 63)
        self.tick(83)
        self.assertEqual(life.model.remaining("water", 83), before)
        self.window.state = replace(self.window.state, quiet_mode=False)
        life.presence = SessionPresence(lambda: False)
        self.tick(90)
        self.assertEqual(life.model.remaining("water", 90), before)

    def test_toilet_departure_waits_without_guessing_return(self):
        life = self.offer()
        with patch("lulu_pet.life_controller.time.monotonic", return_value=62.1):
            life.respond("toilet", "done", life.model.offer_token)
            self.assertFalse(life.away)
            self.assertEqual(life.model.pending, ("water",))
            life.respond("water", "later", life.model.offer_token)
        self.assertTrue(life.away)
        self.assertFalse(life.model.pending)
        self.assertEqual(life.model.next_due("water"), 662.1)
        self.tick(65)
        remaining = life.model.remaining("water", 65)
        self.tick(90)
        self.assertEqual(life.model.remaining("water", 90), remaining)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=91):
            self.window._on_press(self.event(96, 75))
            self.window._on_release(self.event(96, 75))
        self.assertFalse(life.away)

    def test_toilet_waiting_reaches_nest_and_stays_until_explicit_return(self):
        from lulu_pet.movement import Point
        life = self.offer()
        self.root.geometry("+650+360")
        self.root.update_idletasks()
        self.window.home_position = Point(650, 360)
        self.window.nest_position = Point(420, 360)
        self.window.nest_enabled = True
        self.window.last_motion_at = 62.1
        with patch("lulu_pet.life_controller.time.monotonic", return_value=62.1):
            life.respond("toilet", "done", life.model.offer_token)
            life.respond("water", "skip", life.model.offer_token)
        before_bond = self.window.bond
        phases = set()
        for frame in range(300):
            now = 62.2 + frame/30
            with patch("time.monotonic", return_value=now), patch("time.time", return_value=self.wall+now):
                self.window._advance_state()
                self.root.after_cancel(self.window.state_job)
                self.window._advance_motion()
                self.root.after_cancel(self.window.motion_job)
                self.window._show_current_frame()
            self.root.update_idletasks()
            phases.add(self.window.nest_phase)
        self.assertTrue({"going", "resting"} <= phases)
        self.assertEqual(self.window.companion.action, Action.SLEEP)
        self.assertEqual(self.window.animator.sleep_family, "nest")
        self.assertIsNone(self.window.companion.sleep_until)
        self.assertTrue(life.away)
        self.assertEqual(self.window.bond, before_bond)
        with patch("time.monotonic", return_value=73):
            life.return_from_away()
        self.assertFalse(life.away)
        self.assertEqual(self.window.companion.action, Action.WAKE)
        self.assertIsNone(self.window.nest_phase)

    def test_stale_token_cannot_complete_new_offer(self):
        life = self.offer()
        before = life.model.pending
        self.assertFalse(life.respond("water", "done", life.model.offer_token-1))
        self.assertEqual(life.model.pending, before)

    def test_rest_item_reuses_countdown_without_losing_cup_close(self):
        from lulu_pet.work_buddy import WorkBuddy
        from lulu_pet.rest_session import RestPhase
        life = self.prepare()
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.work_buddy = WorkBuddy.new(0, 1)
        life.model.configure(replace(life.model.options, water_enabled=False, toilet_enabled=False), 0)
        self.tick(30)
        self.tick(60)
        self.tick(66)
        self.assertEqual(life.model.pending, ("rest",))
        with patch("lulu_pet.pet_window.time.monotonic", return_value=66.1), patch("lulu_pet.life_controller.time.monotonic", return_value=66.1):
            life.respond("rest", "done", life.model.offer_token)
        self.assertFalse(life.prompt.visible)
        self.assertEqual(self.window.rest_session.phase, RestPhase.RESTING)
        self.assertEqual(self.window.companion.action, Action.REST_START)
        self.assertEqual(self.window.rest_session.settle_after, 3.9)

    def test_mixed_move_and_work_rest_open_one_session_after_independent_choices(self):
        from lulu_pet.rest_session import RestPhase
        from lulu_pet.work_buddy import WorkBuddy

        life = self.prepare()
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.work_buddy = WorkBuddy.new(0, 1)
        life.model.configure(replace(life.model.options, toilet_enabled=False, move_enabled=True, move_minutes=1), 0)
        self.tick(30)
        self.tick(60)
        self.tick(62)
        self.assertEqual(life.model.pending, ("water", "rest", "move"))
        with patch("time.monotonic", return_value=62.2), patch.object(self.window, "_start_rest_now", wraps=self.window._start_rest_now) as rest:
            life.prompt.buttons["rest", "done"].invoke()
            life.prompt.buttons["move", "done"].invoke()
            self.assertEqual(life.model.pending, ("water",))
            self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
            life.prompt.buttons["water", "later"].invoke()
            rest.assert_called_once_with()
        self.assertEqual(self.window.rest_session.phase, RestPhase.RESTING)
        self.assertAlmostEqual(life.model.next_due("water"), 662.2)

    def test_move_done_does_not_replace_work_rest_snooze(self):
        from lulu_pet.rest_session import RestPhase
        from lulu_pet.work_buddy import WorkBuddy

        life = self.prepare()
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.work_buddy = WorkBuddy.new(0, 1)
        life.model.configure(replace(life.model.options, water_enabled=False, toilet_enabled=False,
                                     move_enabled=True, move_minutes=1), 0)
        self.tick(30)
        self.tick(60)
        self.tick(63)
        self.assertEqual(life.model.pending, ("rest", "move"))
        with patch("time.monotonic", return_value=63.2):
            life.prompt.buttons["rest", "later"].invoke()
            life.prompt.buttons["move", "done"].invoke()
        self.assertEqual(self.window.rest_session.phase, RestPhase.RESTING)
        self.assertAlmostEqual(life.model.next_due("rest"), 663.2)

    def test_calendar_only_card_acknowledgement_leaves_companion_idle(self):
        life = self.prepare()
        life.model.configure(replace(life.model.options, water_enabled=False, toilet_enabled=False,
                                     meal_enabled=True), 0)
        start = datetime(2026, 10, 23, 11, 59)
        for now in (30, 60):
            life.tick(now, self.wall+now, start+timedelta(seconds=now))
        self.root.update_idletasks()
        self.assertTrue(life.prompt.visible)
        self.assertEqual(life.model.pending, ("meal",))
        self.assertIsNone(life.offer_action)
        self.assertEqual(self.window.companion.action, Action.NONE)
        with patch("time.monotonic", return_value=61):
            life.prompt.buttons["meal", "done"].invoke()
        self.assertFalse(life.prompt.visible)
        self.assertEqual(life.model.snapshot(61, self.wall+61).meal_calendar.state, "done")

    def test_calendar_card_waits_for_manual_interaction_menu_or_settings(self):
        start = datetime(2026, 10, 23, 11, 59)
        for interaction in ("manual", "menu", "settings"):
            with self.subTest(interaction=interaction):
                life = self.prepare()
                life.model.configure(replace(life.model.options, water_enabled=False, toilet_enabled=False,
                                             meal_enabled=True), 0)
                life.tick(30, self.wall+30, start+timedelta(seconds=30))
                if interaction == "manual":
                    life.on_manual_interaction(59)
                with patch.object(self.window.menu, "winfo_ismapped", return_value=interaction == "menu"), \
                        patch.object(self.window, "_settings_visible", return_value=interaction == "settings"):
                    life.tick(60, self.wall+60, start+timedelta(seconds=60))
                self.assertIsNone(life.prompt)
                self.assertEqual(life.model.snapshot(60, self.wall+60).meal_calendar.state, "deferred")
                release = 62
                life.tick(release, self.wall+release, start+timedelta(seconds=release))
                self.root.update_idletasks()
                self.assertTrue(life.prompt.visible)
                self.assertEqual(life.model.pending, ("meal",))

    def test_automatic_sleep_can_be_woken_for_reminder(self):
        from lulu_pet.companion import sleep, advance
        life = self.prepare()
        self.window.companion = sleep(self.window.companion, 0)
        self.tick(30)
        self.tick(60)
        self.assertEqual(self.window.companion.action, Action.WAKE)
        self.window.companion = advance(self.window.companion, 62)
        self.tick(64)
        self.assertTrue(life.prompt.visible)

    def test_panel_shows_wall_time_only_while_the_timer_is_running(self):
        life = self.prepare()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=10), \
             patch("lulu_pet.life_controller.time.monotonic", return_value=10), \
             patch("lulu_pet.life_controller.time.time", return_value=self.wall+10):
            life.open_panel()
        due = datetime.fromtimestamp(self.wall+60).strftime("%H:%M")
        self.assertEqual(life.panel.remaining["water"].get(), "00:50 · 约 " + due)
        self.window.state = replace(self.window.state, quiet_mode=True)
        life.refresh_panel(10, self.wall+10, datetime(2026, 10, 23, 12))
        self.assertEqual(life.panel.remaining["water"].get(), "00:50")

    def test_manual_done_shows_brief_confirmation_without_a_new_timer(self):
        life = self.prepare()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=10), \
             patch("lulu_pet.life_controller.time.monotonic", return_value=10), \
             patch("lulu_pet.life_controller.time.time", return_value=self.wall+10):
            life.open_panel()
        with patch("lulu_pet.life_controller.time.monotonic", return_value=20), \
             patch("lulu_pet.life_controller.time.time", return_value=self.wall+20):
            life.manual_done("water")
        self.assertEqual(life.panel.status.get(), "已记录喝水")
        life.refresh_panel(26, self.wall+26, datetime(2026, 10, 23, 12))
        self.assertEqual(life.panel.status.get(), "设置已打开，计时继续，到期后暂缓展示")

    def test_panel_shows_dnd_instead_of_a_misleading_countdown(self):
        life = self.prepare()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=10), patch("lulu_pet.life_controller.time.time", return_value=self.wall+10):
            life.open_panel()
            life.set_mute(30)
        self.assertEqual(life.panel.remaining["water"].get(), "免打扰中")
        self.assertEqual(life.panel.remaining["toilet"].get(), "免打扰中")
        self.assertEqual(life.panel.remaining["rest"].get(), "关闭")
        with patch("lulu_pet.pet_window.time.monotonic", return_value=20), patch("lulu_pet.life_controller.time.time", return_value=self.wall+20):
            life.set_mute(None)
        self.assertEqual(life.model.next_due("water"), 80)

    def test_rest_interval_changed_during_global_pause_does_not_double_shift(self):
        from lulu_pet.work_buddy import WorkBuddy
        life = self.prepare()
        self.window.state = replace(self.window.state, work_mode=True)
        self.window.work_buddy = WorkBuddy.new(0, 25)
        self.tick(30)
        self.window.paused_var.set(True)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=40):
            self.window._toggle_paused()
        with patch("lulu_pet.life_controller.time.monotonic", return_value=70):
            life.apply_options(life.model.options, 75, 2)
        self.window.paused_var.set(False)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            self.window._toggle_paused()
        self.assertEqual(life.model.next_due("rest"), 100+75*60)
