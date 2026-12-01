from dataclasses import replace
import unittest

from lulu_pet.companion import Action, Companion, advance, autonomous, begin, greet, play, pose_for, release_head, stroke_head, touch_head


class ReactionChainTests(unittest.TestCase):
    def test_comfortable_pet_ends_with_an_active_nuzzle(self):
        state = touch_head(Companion.new(0), 1)
        state = stroke_head(stroke_head(state, 1.2), 1.4)
        state = release_head(state, 2)
        self.assertEqual(advance(state, 2.9).action, Action.CUDDLE)
        self.assertEqual(advance(advance(state, 2.9), 4.5).action, Action.NONE)

    def test_repeated_tickles_guard_belly_then_peek_without_restarting(self):
        state = play(Companion.new(0), Action.TICKLE, 1)
        state = play(play(state, Action.TICKLE, 1.3), Action.TICKLE, 1.6)
        self.assertEqual(state.started_at, 1)
        self.assertEqual(advance(state, 2.79).action, Action.TICKLE)
        state = advance(state, 2.8)
        self.assertEqual(state.action, Action.BELLY_GUARD)
        self.assertAlmostEqual(2.8 - state.started_at, 9 / 30)
        self.assertEqual(pose_for(state, 3.0).clip, "social")
        state = advance(state, 3.71)
        self.assertEqual(state.action, Action.PEEK)
        self.assertTrue(state.peek_from_belly)
        self.assertEqual(play(state, Action.TICKLE, 4.8), state)
        idle = advance(state, 6)
        self.assertEqual(idle.action, Action.NONE)
        self.assertFalse(idle.peek_from_belly)

    def test_late_third_tickle_uses_standing_guard_entrance_after_recovery(self):
        state = play(Companion.new(0), Action.TICKLE, 1)
        state = play(play(state, Action.TICKLE, 1.4), Action.TICKLE, 3.0)
        self.assertEqual(advance(state, 3.19).action, Action.TICKLE)
        guard = advance(state, 3.2)
        self.assertEqual(guard.action, Action.BELLY_GUARD)
        self.assertEqual(guard.started_at, 3.2)

    def test_peek_variant_only_follows_belly_guard(self):
        guard = begin(Companion.new(0), Action.CAP_GUARD, 1)
        peek = begin(guard, Action.PEEK, 2)
        self.assertFalse(peek.peek_from_belly)

    def test_waiting_highfive_inspects_palm_then_raises_it(self):
        state = begin(Companion.new(0), Action.HIGHFIVE, 0)
        self.assertEqual(pose_for(state, 2).clip, "social")
        self.assertEqual(pose_for(state, 2).frame, 4)
        self.assertEqual(pose_for(state, 3).clip, "highfive")

    def test_hat_has_a_satisfied_ending_and_delayed_ticks_do_not_stick(self):
        state = begin(Companion.new(0), Action.HAT, 1)
        self.assertEqual(advance(state, 3.69).action, Action.HAT)
        self.assertEqual(advance(state, 3.71).action, Action.NOD)
        self.assertEqual(advance(state, 100).action, Action.NONE)

    def test_familiar_stories_are_infrequent_and_respect_quiet_gate(self):
        state = Companion.new(0)
        self.assertEqual(autonomous(state, 200, False, familiar=True), state)
        first = autonomous(state, 200, True, familiar=True)
        self.assertEqual(first.action, Action.HAT_TILT)
        self.assertGreaterEqual(first.next_story_at, 380)
        second = autonomous(advance(first, 205), 400, True, familiar=True)
        self.assertEqual(second.action, Action.BAG_SEARCH)
        leaf = advance(second, 401.1)
        self.assertEqual(leaf.action, Action.WRONG_ITEM)
        self.assertEqual(advance(second, 410).action, Action.NONE)

    def test_special_greeting_and_invitation_follow_local_preference(self):
        for favorite, expected in (("pet", Action.NUZZLE), ("highfive", Action.HIGHFIVE), ("fetch", Action.INVITE_PLAY)):
            state = greet(Companion.new(0), 1, favorite)
            self.assertEqual(state.action, Action.GREET)
            self.assertEqual(advance(state, 2.3).action, expected)
