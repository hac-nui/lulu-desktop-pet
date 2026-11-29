import unittest
from lulu_pet.companion import Companion, Action, begin, highfive, sleep, touch_head, feed


class RepeatedRequestTests(unittest.TestCase):
    def test_repeated_highfive_and_sleep_keep_the_original_clock(self):
        state = highfive(Companion.new(0), 2)
        self.assertEqual(highfive(state, 2.2), state)
        state = sleep(Companion.new(0), 2, 20)
        self.assertEqual(sleep(state, 2.2, 20), state)

    def test_repeated_pet_does_not_restart_enter_but_still_counts_three_pokes(self):
        state = touch_head(Companion.new(0), 2, held=False)
        again = touch_head(state, 2.2, held=False)
        self.assertEqual(again.started_at, state.started_at)
        self.assertEqual(touch_head(again, 2.4, held=False).action, Action.PROTECT)

    def test_repeated_full_response_does_not_restart(self):
        state = feed(Companion.new(0), 0)
        state = begin(state, Action.NONE, 6)
        state = feed(state, 6)
        self.assertEqual(feed(state, 6.2).started_at, state.started_at)
