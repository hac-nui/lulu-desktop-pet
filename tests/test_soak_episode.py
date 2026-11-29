from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from soak_stories import episode_due_for_evaluation
from lulu_pet.companion import Action


class SoakEpisodeTests(unittest.TestCase):
    def test_minimum_observation_window_is_not_shortened(self):
        self.assertFalse(episode_due_for_evaluation(Action.NONE, False, 19.9))
        self.assertTrue(episode_due_for_evaluation(Action.NONE, False, 20))

    def test_legitimate_reminder_feedback_can_settle_after_the_boundary(self):
        self.assertFalse(episode_due_for_evaluation(Action.WATER_THANKS, False, 20.1))
        self.assertFalse(episode_due_for_evaluation(Action.REST_CLOSE, False, 21))
        self.assertTrue(episode_due_for_evaluation(Action.NONE, False, 23))

    def test_stuck_action_or_game_is_evaluated_as_a_failure_by_the_upper_bound(self):
        self.assertFalse(episode_due_for_evaluation(Action.NONE, True, 34.9))
        self.assertTrue(episode_due_for_evaluation(Action.WORK_BREATHE, False, 35))
        self.assertTrue(episode_due_for_evaluation(Action.NONE, True, 35))
