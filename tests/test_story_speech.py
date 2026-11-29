from dataclasses import replace
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest

from lulu_pet.companion import Action, Companion, advance, begin, pose_for
from lulu_pet.displays import Rect
from lulu_pet.gift_gesture import (
    GIFT_FPS, GIFT_LAST_FRAME, GIFT_TAKE_JOIN, GIFT_TIMEOUT_START, GIFT_WAIT_START, gift_orange,
)
from lulu_pet.ground_game import GroundGame, GroundPhase
from lulu_pet.movement import Point
from lulu_pet.speech import SpeechPolicy, SpeechBubble
from lulu_pet.behavior_options import BehaviorOptions
from lulu_pet.preferences import load_preferences, save_preferences


class StoryTests(unittest.TestCase):
    def test_cup_story_has_prepare_adjust_wait_and_close(self):
        state = begin(Companion.new(0), Action.CUP_ENTER, 0)
        self.assertEqual(advance(state, 1.3).action, Action.CUP_STEADY)
        self.assertEqual(advance(state, 3.7).action, Action.CUP_WAIT)
        self.assertEqual(advance(state, 7.7).action, Action.REST_CLOSE)
        self.assertEqual(advance(state, 8.6).action, Action.NONE)
        self.assertEqual(pose_for(state, 0).clip, "idle")

    def run_gift(self, respond):
        origin = Point(400, 300)
        game = GroundGame(origin, Rect(0, 0, 1400, 900), 0, mode="gift")
        phases = set()
        return_frames = []
        for frame in range(1200):
            now = frame / GIFT_FPS
            game.advance(now, origin)
            phases.add(game.phase)
            name, age = game.presentation(now)
            index = round(age * GIFT_FPS)
            if game.phase == GroundPhase.BACK:
                return_frames.append(index)
                if not respond:
                    center = gift_orange(game.direction, index)
                    self.assertEqual(game.ball_position, Point(round(origin.x + center.x), round(origin.y + center.y)))
            if game.phase == GroundPhase.WAIT and respond:
                game.tap(now)
                self.assertEqual(game.opacity, 0)
                game.tap(now)
            if not game.active:
                break
        self.assertFalse(game.active)
        self.assertIn(GroundPhase.BACK, phases)
        if respond:
            self.assertGreaterEqual(return_frames[0], GIFT_TAKE_JOIN)
            self.assertLess(return_frames[-1], GIFT_TIMEOUT_START)
        else:
            self.assertGreaterEqual(return_frames[0], GIFT_TIMEOUT_START)
        return game, phases

    def test_gift_has_one_response_round_and_no_relaunch(self):
        game, phases = self.run_gift(True)
        self.assertEqual(game.round_index, 1)
        self.assertTrue(game.success)
        self.assertEqual(phases, {GroundPhase.REACH, GroundPhase.WAIT, GroundPhase.BACK, GroundPhase.DONE})

    def test_unanswered_gift_returns_without_reward(self):
        game, _ = self.run_gift(False)
        self.assertEqual(game.round_index, 0)
        self.assertFalse(game.success)
        rest = gift_orange(game.direction, 0)
        self.assertEqual(game.ball_position, Point(game.origin.x + round(rest.x), game.origin.y + round(rest.y)))

    def test_gift_hold_tracks_paw_and_take_starts_with_the_last_painted_pose(self):
        origin = Point(400, 300)
        game = GroundGame(origin, Rect(0, 0, 1400, 900), 0, mode="gift", preferred_direction=-1)
        wait_at = (GIFT_LAST_FRAME + 1) / GIFT_FPS
        game.advance(wait_at, origin)
        self.assertEqual(game.phase, GroundPhase.WAIT)
        held_position = game.ball_position
        blink_at = wait_at + 41 / GIFT_FPS
        game.advance(blink_at, origin)
        name, age = game.presentation(blink_at)
        index = round(age * GIFT_FPS)
        self.assertEqual(name, "ground-gift-left")
        self.assertGreater(index, GIFT_WAIT_START)
        self.assertNotEqual(game.ball_position, held_position)
        center = gift_orange(game.direction, index)
        self.assertEqual(game.ball_position, Point(round(origin.x + center.x), round(origin.y + center.y)))
        click_at = blink_at + .024
        game.tap(click_at)
        self.assertEqual(game.presentation(click_at), (name, age))
        self.assertTrue(game.success)
        self.assertEqual(game.opacity, 0)


class SpeechPolicyTests(unittest.TestCase):
    def test_disabled_and_blocked_events_never_queue(self):
        policy = SpeechPolicy()
        self.assertFalse(policy.emit("cup_ready", 0, enabled=False))
        self.assertFalse(policy.emit("cup_ready", 1, enabled=True, blocked=True))
        self.assertIsNone(policy.tick(10))

    def test_cooldown_expiry_and_duplicate_token_are_bounded(self):
        policy = SpeechPolicy()
        self.assertTrue(policy.emit("cup_ready", 0, enabled=True, token="one"))
        self.assertTrue(policy.tick(1))
        self.assertFalse(policy.emit("cup_reply", 1, enabled=True))
        self.assertIsNone(policy.tick(5))
        self.assertFalse(policy.emit("cup_ready", 25, enabled=True, token="one"))
        for i in range(80):
            policy.emit("cup_ready", 30+i*30, enabled=True, token=str(i))
        self.assertLessEqual(len(policy.seen), 32)

    def test_reminder_preempts_bubble_without_replaying_it(self):
        policy = SpeechPolicy()
        policy.emit("gift_received", 0, enabled=True)
        self.assertIsNone(policy.tick(1, blocked=True))
        self.assertIsNone(policy.tick(2))

    def test_unknown_events_are_rejected_and_text_is_short(self):
        policy = SpeechPolicy()
        self.assertFalse(policy.emit("arbitrary external text", 0, enabled=True))
        policy.emit("gift_timeout", 1, enabled=True)
        self.assertLessEqual(len(policy.tick(1)), 42)

    def test_speech_opt_in_migrates_with_exclusive_backup_without_history(self):
        self.assertFalse(BehaviorOptions().speech_enabled)
        with self.assertRaises(ValueError):
            BehaviorOptions(speech_enabled="yes")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            original = b'{"version":3,"behavior":{"preferred":"tidy","less":"play","reduced_motion":true},"bond":{"pets":42}}'
            path.write_bytes(original)
            prefs = load_preferences(path)
            changed = replace(prefs, behavior=replace(prefs.behavior, speech_enabled=True))
            save_preferences(path, changed)
            self.assertEqual(load_preferences(path), changed)
            self.assertEqual(path.with_name("settings.before-v3.6-backup.json").read_bytes(), original)
            save_preferences(path, prefs)
            self.assertEqual(path.with_name("settings.before-v3.6-backup.json").read_bytes(), original)
            self.assertNotIn("speech_history", json.loads(path.read_text()))


class SpeechWindowTests(unittest.TestCase):
    def test_explicit_readable_surface_sits_beside_the_actor_and_all_padding_dismisses(self):
        root = tk.Tk()
        root.geometry('288x312+650+360')
        root.update()
        dismissed = []
        bubble = SpeechBubble(root, lambda: dismissed.append(True))
        try:
            actor = Rect(650, 360, 288, 312)
            bubble.show('这下稳稳的。', Rect(0, 0, 1920, 1080), anchor=actor)
            root.update()
            self.assertGreaterEqual(bubble.window.winfo_x(), actor.x+actor.width)
            self.assertGreaterEqual(bubble.window.winfo_y(), actor.y)
            self.assertEqual(bubble.label.cget('foreground'), '#18352b')
            self.assertEqual(bubble.label.cget('background'), '#ffffff')
            bubble.window.event_generate('<Button-1>', x=1, y=1)
            root.update()
            self.assertEqual(dismissed, [True])
        finally:
            bubble.close()
            root.destroy()

    def test_single_nonactivating_bubble_stays_in_bounds_and_closes_cleanly(self):
        from lulu_pet.window_styles import NOACTIVATE
        from window_test_support import overlay_input_style
        root = tk.Tk()
        root.geometry("192x208+700+550")
        root.update_idletasks()
        bubble = SpeechBubble(root, lambda: None)
        try:
            for scale in (1, 1.5, 2):
                root.tk.call("tk", "scaling", scale*96/72)
                bubble.show("这下稳稳的，等你有空再玩。", Rect(0, 0, 800, 600))
                root.update_idletasks()
                self.assertLessEqual(bubble.window.winfo_x()+bubble.window.winfo_width(), 800)
                self.assertLessEqual(bubble.window.winfo_y()+bubble.window.winfo_height(), 600)
                self.assertTrue(overlay_input_style(bubble.window) & NOACTIVATE)
                bubble.hide()
                self.assertFalse(bubble.visible)
            bubble.close()
            bubble.close()
            self.assertTrue(bubble.closed)
        finally:
            root.destroy()
