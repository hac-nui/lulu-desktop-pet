import unittest

from lulu_pet.companion_policy import CompanionPolicy


class CompanionPolicyTests(unittest.TestCase):
    def autonomous(self, **changes):
        values = dict(quiet_mode=False, mood_allowed=True, returning=False, nap_after_return=False,
                      settings_visible=False, rest_idle=True, menu_open=False)
        values.update(changes)
        return CompanionPolicy.autonomous_allowed(**values)

    def test_autonomous_actions_require_an_unblocked_idle_context(self):
        self.assertTrue(self.autonomous())
        for blocked in ({"quiet_mode": True}, {"mood_allowed": False}, {"returning": True},
                        {"nap_after_return": True}, {"settings_visible": True},
                        {"rest_idle": False}, {"menu_open": True}):
            with self.subTest(blocked=blocked):
                self.assertFalse(self.autonomous(**blocked))

    def test_reminder_clock_pause_is_separate_from_presentation_delay(self):
        paused = CompanionPolicy.reminder_clock_paused(
            paused=False, quiet_mode=False, hidden=False, away=False, session_available=True)
        self.assertFalse(paused)
        blocked = CompanionPolicy.reminder_presentation_blocked(
            interacting=False, settings_visible=True, panel_visible=False,
            menu_open=False, rest_idle=True, returning=False, manual_waiting=False,
            action_available=True)
        self.assertTrue(blocked)

    def test_reminder_clock_freezes_for_each_real_pause_reason(self):
        values = dict(paused=False, quiet_mode=False, hidden=False, away=False, session_available=True)
        for reason in values:
            with self.subTest(reason=reason):
                changed = dict(values)
                changed[reason] = reason != "session_available"
                self.assertTrue(CompanionPolicy.reminder_clock_paused(**changed))


if __name__ == "__main__":
    unittest.main()
