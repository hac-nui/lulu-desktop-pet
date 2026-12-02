from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_life_controller as reminder_tests
import test_orange_relay_window as orange_tests
from lulu_pet.fetch_game import FetchPhase
from lulu_pet.companion import sleep
from lulu_pet.minigames import RhythmPhase
from lulu_pet.movement import Point
from lulu_pet.window_styles import NOACTIVATE, TRANSPARENT, NativeMouseState
from window_test_support import overlay_input_style


class MinigameWindowTests(unittest.TestCase):
    tearDown = orange_tests.OrangeRelayWindowTests.tearDown
    prepare = reminder_tests.LifeControllerTests.prepare
    tick = reminder_tests.LifeControllerTests.tick

    def setUp(self):
        orange_tests.OrangeRelayWindowTests.setUp(self)
        self.root.update()

    def open_game(self, label, now):
        menu = self.window.games_menu
        index = next(i for i in range(menu.index("end") + 1)
                     if menu.type(i) == "command" and menu.entrycget(i, "label") == label)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
            menu.invoke(index)
        self.root.update_idletasks()

    def advance_game(self, now):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
            self.window._sync_minigames(now)
            self.window._show_current_frame()
        self.root.update_idletasks()

    def palm_event(self, x=0.26, y=0.46):
        label = self.window.label
        return SimpleNamespace(x_root=label.winfo_rootx() + round(label.winfo_width() * x),
                               y_root=label.winfo_rooty() + round(label.winfo_height() * y))

    def press_palm(self, now):
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
            self.window._on_press(self.palm_event())

    def test_mapped_basket_round_uses_real_toy_handlers_and_offers_restart(self):
        self.open_game("橘子投篮 · 三投", 100.0)
        hoop_window = self.window.hoop_window.window
        card = self.window.game_card
        card_geometry = card.window.winfo_geometry()
        self.assertEqual(overlay_input_style(hoop_window) & (TRANSPARENT | NOACTIVATE), TRANSPARENT | NOACTIVATE)
        self.assertFalse(overlay_input_style(card.window) & TRANSPARENT)
        self.assertEqual([button.cget("text") for button in card.controls.winfo_children()], ["结束"])
        basket = self.window.basket_game
        game = self.window.fetch_game
        toy = self.window.toy_window
        now = 101.0
        for x in (basket.hoop.x, basket.hoop.x + basket.hoop.width, basket.hoop.x):
            game.advance(now, game.origin)
            self.window._advance_fetch(now, 1 / 60)
            self.root.update_idletasks()
            position = game.ball_position
            side = toy.image.width()
            event = SimpleNamespace(x=side // 2, y=side // 2, x_root=position.x, y_root=position.y)
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now), \
                    patch("lulu_pet.toy_window.native_mouse_state",
                          return_value=NativeMouseState(position, True, 1, None)):
                toy._press(event)
            end = SimpleNamespace(x_root=x, y_root=basket.hoop.y - 60)
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now + 0.1):
                toy._drag(end)
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now + 0.4):
                toy._release(end)
            self.assertEqual(game.phase, FetchPhase.FLIGHT)
            self.advance_game(now + 0.4)
            self.assertTrue(overlay_input_style(card.window) & TRANSPARENT)
            self.assertEqual(card.window.winfo_geometry(), card_geometry)
            now += 0.4
            for _ in range(1800):
                now += 1 / 60
                with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                    self.window._advance_fetch(now, 1 / 60)
                self.root.update_idletasks()
                if game.phase in {FetchPhase.READY, FetchPhase.DONE}:
                    break
            self.assertIn(game.phase, {FetchPhase.READY, FetchPhase.DONE})
            self.assertTrue(self.window.game_busy)
        self.assertEqual((basket.shots, basket.score), (3, 2))
        self.assertIsNone(self.window.fetch_game)
        self.assertFalse(overlay_input_style(card.window) & TRANSPARENT)
        self.assertEqual(card.window.winfo_geometry(), card_geometry)
        buttons = {button.cget("text"): button for button in card.controls.winfo_children()}
        with patch("lulu_pet.pet_window.time.monotonic", return_value=now + 1):
            buttons["再来一局"].invoke()
        self.assertEqual(self.window.basket_game.shots, 0)
        self.assertFalse(self.window.pending_fetch)
        self.window._on_close(None)
        self.assertFalse(self.window.game_busy)
        self.assertFalse(self.window.closed)

    def test_basket_tap_keeps_the_shot_and_the_grab_position(self):
        self.open_game("橘子投篮 · 三投", 100.0)
        game = self.window.fetch_game
        center = game.ball_position
        game.grab(100.1, center)
        game.release(100.2, Point(center.x, center.y + 2))
        self.assertEqual(game.phase, FetchPhase.READY)
        self.assertEqual(game.ball_position, center)
        self.assertEqual(game.basket.shots, 0)

    def test_pending_basket_shows_what_is_happening_and_can_be_cancelled(self):
        self.window.companion = sleep(self.window.companion, 98.0)
        self.open_game("橘子投篮 · 三投", 100.0)
        self.assertTrue(self.window.pending_fetch)
        self.assertIsNone(self.window.fetch_game)
        self.assertEqual(self.window.game_card.heading.cget("text"), "噜噜在准备")
        menu = self.window.games_menu
        self.window._sync_games_menu()
        self.assertEqual(menu.entrycget(3, "state"), "disabled")
        self.assertIn("准备中", menu.entrycget(3, "label"))
        self.assertEqual(menu.entrycget(self.window.cancel_fetch_index, "state"), "normal")
        menu.invoke(self.window.cancel_fetch_index)
        self.assertFalse(self.window.pending_fetch)
        self.assertIsNone(self.window.game_card)

    def test_pending_basket_card_is_destroyed_when_another_interaction_wins(self):
        for interaction in (self.window._pat_from_menu, self.window._highfive_from_menu):
            with self.subTest(interaction=interaction.__name__):
                self.window.companion = sleep(self.window.companion, 98.0)
                self.open_game("橘子投篮 · 三投", 100.0)
                card = self.window.game_card.window
                with patch("lulu_pet.pet_window.time.monotonic", return_value=100.1):
                    interaction()
                self.assertFalse(self.window.pending_fetch)
                self.assertIsNone(self.window.game_card)
                self.assertFalse(card.winfo_exists())
                cancel = self.window.cancel_fetch_index
                self.assertEqual(self.window.games_menu.entrycget(cancel, "state"), "disabled")
                with patch("lulu_pet.pet_window.time.monotonic", return_value=105.0):
                    self.window._advance_state()
                self.assertFalse(self.window.game_busy)
                self.assertIsNone(self.window.game_card)
                self.open_game("橘子投篮 · 三投", 106.0)
                self.assertTrue(self.window.pending_fetch or self.window.game_busy)
                self.window.games_menu.invoke(cancel)
                self.assertFalse(self.window.pending_fetch or self.window.game_busy)
                self.assertIsNone(self.window.game_card)

    def test_rhythm_uses_rendered_palm_and_can_retry_or_cancel(self):
        self.open_game("节奏击掌", 100.0)
        rhythm = self.window.rhythm_game
        self.assertEqual(rhythm.phase, RhythmPhase.DEMO)
        self.advance_game(103.0)
        self.assertEqual(rhythm.phase, RhythmPhase.INPUT)
        non_hand = self.palm_event(0.55, 0.57)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=103.1):
            self.window._on_press(non_hand)
        self.assertEqual(rhythm.hits, 0)
        self.assertIsNone(self.window.drag_offset)
        self.press_palm(103.2)
        self.assertEqual(rhythm.hits, 1)
        self.advance_game(104.2)
        self.assertEqual(rhythm.phase, RhythmPhase.MISSED)
        buttons = {button.cget("text"): button for button in self.window.game_card.controls.winfo_children()}
        with patch("lulu_pet.pet_window.time.monotonic", return_value=104.3):
            buttons["再试一次"].invoke()
        self.assertEqual(rhythm.phase, RhythmPhase.DEMO)
        self.assertFalse(rhythm.retry_available)
        self.window.paused_var.set(True)
        self.window._toggle_paused()
        self.assertFalse(self.window.game_busy)
        self.assertIsNone(self.window.game_card)

    def test_mapped_rhythm_finishes_two_three_and_four_beats_then_closes(self):
        self.open_game("节奏击掌", 100.0)
        rhythm = self.window.rhythm_game
        now = 100.0
        for beats in (2, 3, 4):
            self.assertEqual(rhythm.beats, beats)
            now += 3.6
            self.advance_game(now)
            self.assertEqual(rhythm.phase, RhythmPhase.INPUT)
            for offset in rhythm.patterns[rhythm.level]:
                self.advance_game(now + offset)
                self.press_palm(now + offset)
            self.assertEqual(rhythm.hits, beats)
            now += rhythm.patterns[rhythm.level][-1]
            if beats < 4:
                self.assertEqual(rhythm.phase, RhythmPhase.NEXT)
                now += 0.8
                self.advance_game(now)
        self.assertEqual(rhythm.phase, RhythmPhase.DONE)
        self.assertTrue(self.window.game_busy)
        self.advance_game(now + 10)
        self.assertFalse(self.window.game_busy)
        self.assertIsNone(self.window.game_card)

    def test_due_reminders_wait_for_the_entire_minigame(self):
        life = self.prepare()
        self.tick(30)
        self.open_game("节奏击掌", 59.5)
        self.advance_game(62.0)
        self.assertTrue(self.window.game_busy)
        self.assertIsNone(self.window.fetch_game)
        self.tick(62.0)
        self.assertEqual(life.model.pending, ())
        with patch("lulu_pet.pet_window.time.monotonic", return_value=63):
            self.window._cancel_fetch()
        self.tick(63)
        self.tick(65)
        self.assertEqual(life.model.pending, ("water", "toilet"))
        self.assertTrue(life.prompt.visible)
