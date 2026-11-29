import unittest

from lulu_pet.companion import Action, Companion, advance, feed, sleep, touch_head, release_head
from lulu_pet import companion, interaction


class HatPlayTests(unittest.TestCase):
    def test_balancing_has_a_complete_ending_and_cannot_restart_itself(self):
        state = companion.balance_hat(Companion.new(0), 1)
        self.assertEqual(state.action.value, "balance")
        self.assertEqual(companion.balance_hat(state, 1.2), state)
        self.assertEqual(advance(state, 4.1).action, Action.NOD)
        self.assertEqual(advance(state, 5).action, Action.NONE)

    def test_one_cap_click_protects_without_counting_a_head_poke(self):
        state = companion.guard_hat(Companion.new(0), 1)
        self.assertEqual(state.action.value, "cap_guard")
        self.assertEqual(state.head_clicks, ())
        self.assertEqual(companion.guard_hat(state, 1.2), state)
        self.assertEqual(advance(state, 2.3).action, Action.NONE)

    def test_hat_play_respects_meals_and_wakes_before_playing(self):
        eating = feed(Companion.new(0), 1)
        self.assertEqual(companion.balance_hat(eating, 2), eating)
        self.assertEqual(companion.guard_hat(eating, 2), eating)
        waking = companion.balance_hat(sleep(Companion.new(0), 0), 1)
        self.assertEqual(waking.action, Action.WAKE)
        self.assertEqual(advance(waking, 2.7).action.value, "balance")

    def test_original_three_head_pokes_still_protect_separately(self):
        state = Companion.new(0)
        for now in (1, 1.3, 1.6):
            state = touch_head(state, now)
            state = release_head(state, now + 0.05)
        self.assertEqual(state.action, Action.PROTECT)

    def test_cap_region_scales_but_does_not_include_the_face(self):
        for scale in (0.6, 1, 1.4):
            self.assertTrue(interaction.is_hat(96 * scale, 30 * scale, 192 * scale, 208 * scale))
            self.assertFalse(interaction.is_hat(96 * scale, 65 * scale, 192 * scale, 208 * scale))
