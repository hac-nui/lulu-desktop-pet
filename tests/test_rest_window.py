from dataclasses import replace
import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, begin
from lulu_pet.rest_session import RestPhase
from lulu_pet.work_buddy import WorkBuddy


class RestWindowTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown
    event = desktop_tests.DesktopWindowV3Tests.event

    def invite(self):
        self.window.work_buddy = WorkBuddy.new(100, 50)
        self.window.rest_session.invite(100)
        self.window.companion = begin(self.window.companion, Action.REST_OFFER, 100)
        self.window._sync_rest_window(106)

    def test_offer_buttons_snooze_once_and_close_cup(self):
        self.invite()
        controls = self.window.rest_window
        self.assertTrue(controls.visible)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=106):
            controls.buttons[1].invoke()
        self.assertEqual(self.window.work_buddy.next_break_at, 706)
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
        self.assertEqual(self.window.companion.action, Action.REST_CLOSE)
        self.assertFalse(controls.visible)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=107):
            controls.buttons[1].invoke()
        self.assertEqual(self.window.work_buddy.next_break_at, 706)

    def test_start_stretch_settle_pause_resume_and_finish(self):
        self.invite()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=106):
            self.window.rest_window.buttons[0].invoke()
        self.assertEqual(self.window.companion.action, Action.REST_START)
        self.window._tick_rest(110)
        self.assertEqual(self.window.companion.action, Action.SLEEP)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=120):
            self.window._on_rest_choice("pause")
        self.assertEqual(self.window.rest_session.remaining(1000), 106)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=220):
            self.window._on_rest_choice("resume")
        self.assertEqual(self.window.rest_session.rest_until, 326)
        self.window._tick_rest(327)
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
        self.assertNotEqual(self.window.companion.action, Action.SLEEP)

    def test_head_touch_dismisses_offer_without_changing_reminder_setting(self):
        self.invite()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=106):
            self.window._on_press(self.event(96, 75))
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
        self.assertEqual(self.window.companion.action, Action.PET)
        self.assertEqual(self.window.work_buddy.break_minutes, 50)
        self.assertFalse(self.window.rest_window.visible)

    def test_quiet_dismisses_offer_but_allows_manual_rest(self):
        self.invite()
        self.window.state = replace(self.window.state, quiet_mode=True)
        self.window._tick_rest(106)
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=107):
            self.window._start_rest_now()
        self.assertEqual(self.window.rest_session.phase, RestPhase.RESTING)

    def test_settings_opens_with_current_rest_values(self):
        self.window.rest_minutes = 5
        self.window.work_buddy = WorkBuddy.new(100, 75)
        self.window._open_settings()
        self.assertEqual(self.window.settings_window.rest_var.get(), "5")
        self.assertEqual(self.window.settings_window.break_var.get(), "75")

    def test_offer_timeout_is_finite_and_keeps_single_controls_window(self):
        self.invite()
        controls = self.window.rest_window
        self.window._sync_rest_window(107)
        self.assertIs(self.window.rest_window, controls)
        self.window._tick_rest(118)
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)
        self.assertFalse(controls.visible)
        self.assertEqual(self.window.companion.action, Action.REST_CLOSE)

    def test_cancel_during_stretch_does_not_jump_to_holding_cup(self):
        self.window.rest_session.invite(100)
        self.window.companion = begin(self.window.companion, Action.REST_OFFER, 100)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=101):
            self.window._show_current_frame()
        self.window._dismiss_rest_offer(101)
        self.assertNotEqual(self.window.companion.action, Action.REST_CLOSE)
        self.assertEqual(self.window.rest_session.phase, RestPhase.IDLE)

    def test_changing_interval_while_suspended_starts_full_interval_at_resume(self):
        self.window.work_buddy = WorkBuddy.new(100, 25)
        self.window.rest_pause_var.set(True)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=110):
            self.window._toggle_rest_pause()
        with patch("lulu_pet.pet_window.time.monotonic", return_value=210):
            self.window._apply_rest_settings(75, 5)
        self.window.rest_pause_var.set(False)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=310):
            self.window._toggle_rest_pause()
        self.assertEqual(self.window.work_buddy.next_break_at, 310+75*60)
