import unittest

from lulu_pet.rest_session import RestSession, RestPhase


class RestSessionTests(unittest.TestCase):
    def test_invitation_waits_for_prepare_and_expires_once(self):
        rest = RestSession()
        self.assertTrue(rest.invite(100))
        self.assertFalse(rest.invite(101))
        self.assertFalse(rest.prompt_visible(104))
        self.assertTrue(rest.prompt_visible(105.5))
        self.assertEqual(rest.advance(117.5), "offer_expired")
        self.assertIsNone(rest.advance(118))
        self.assertEqual(rest.phase, RestPhase.IDLE)

    def test_choices_start_snooze_or_skip_without_stacking(self):
        for choice, phase in (("start", RestPhase.RESTING), ("later", RestPhase.IDLE), ("skip", RestPhase.IDLE)):
            rest = RestSession()
            rest.invite(100)
            result = rest.choose(choice, 106, 3)
            self.assertEqual(rest.phase, phase)
            self.assertEqual(result, choice)
            if choice == "start":
                self.assertEqual(rest.rest_until, 286)
            if choice == "later":
                self.assertEqual(rest.snooze_until, 706)
            self.assertIsNone(rest.choose(choice, 107, 3))

    def test_rest_finishes_after_busy_manual_action_and_never_repeats(self):
        rest = RestSession()
        rest.start(0, 1)
        self.assertFalse(rest.should_settle(2))
        self.assertTrue(rest.should_settle(3))
        rest.settled = True
        self.assertFalse(rest.should_settle(4))
        self.assertIsNone(rest.advance(61, can_finish=False))
        self.assertEqual(rest.phase, RestPhase.FINISH)
        self.assertEqual(rest.advance(70), "rest_finished")
        self.assertIsNone(rest.advance(80))

    def test_suspend_and_global_clock_shift_do_not_double_count_overlap(self):
        rest = RestSession()
        rest.start(100, 2)
        rest.suspend(110)
        self.assertFalse(rest.prompt_visible(150))
        self.assertIsNone(rest.advance(500))
        rest.shift_clock(100)
        self.assertEqual(rest.suspended_at, 210)
        delta = rest.resume(230)
        self.assertEqual(delta, 20)
        self.assertEqual(rest.rest_until, 340)
        self.assertIsNone(rest.advance(339))
        self.assertEqual(rest.advance(340), "rest_finished")

    def test_suspended_companion_cannot_offer_and_resume_is_idempotent(self):
        rest = RestSession()
        rest.suspend(0)
        self.assertFalse(rest.invite(1))
        self.assertEqual(rest.resume(10), 10)
        self.assertEqual(rest.resume(11), 0)
        self.assertTrue(rest.invite(12))

    def test_cancel_leaves_no_rest_or_prompt_to_revive(self):
        rest = RestSession()
        rest.start(100, 1)
        rest.cancel()
        self.assertEqual(rest.phase, RestPhase.IDLE)
        self.assertFalse(rest.prompt_visible(105))
        self.assertIsNone(rest.advance(200))

    def test_duration_is_bounded_and_remaining_time_is_nonnegative(self):
        for minutes in (0, 31, True, 1.5):
            with self.assertRaises(ValueError):
                RestSession().start(0, minutes)
        rest = RestSession()
        rest.start(100, 2)
        self.assertEqual(rest.remaining(130), 90)
        self.assertEqual(rest.remaining(250), 0)
