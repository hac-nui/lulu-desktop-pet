import unittest

from lulu_pet.pet_state import (
    PetMood,
    PetState,
    advance_emotion,
    finish_poke,
    is_resting,
    record_interaction,
    set_chase_enabled,
    set_paused,
    set_quiet_mode,
    should_start_chase,
    should_start_autonomous_action,
    start_autonomous_action,
    start_chase,
    start_rest,
)


class PetStateTests(unittest.TestCase):
    def test_inactivity_moves_through_emotions(self):
        state = PetState.new(now=0.0)

        self.assertEqual(advance_emotion(state, now=59.0).mood, PetMood.IDLE)
        self.assertEqual(advance_emotion(state, now=60.0).mood, PetMood.WAITING)
        self.assertEqual(advance_emotion(state, now=180.0).mood, PetMood.CRYING)
        self.assertEqual(advance_emotion(state, now=300.0).mood, PetMood.ANGRY)

    def test_interaction_returns_a_new_happy_state(self):
        state = PetState.new(now=0.0)
        ignored = advance_emotion(state, now=300.0)

        updated = record_interaction(ignored, now=301.0)

        self.assertEqual(updated.mood, PetMood.HAPPY)
        self.assertEqual(updated.last_interaction_at, 301.0)
        self.assertNotEqual(id(ignored), id(updated))

    def test_chase_respects_cooldown(self):
        state = PetState.new(now=0.0)
        angry = advance_emotion(state, now=300.0)

        self.assertTrue(should_start_chase(angry, now=300.0))
        chasing = start_chase(angry, now=300.0)
        poked = finish_poke(chasing, now=305.0)

        self.assertFalse(should_start_chase(poked, now=360.0))
        self.assertFalse(should_start_chase(poked, now=394.0))
        self.assertTrue(should_start_chase(poked, now=395.0))

    def test_chase_can_be_disabled_without_changing_mood(self):
        state = PetState.new(now=0.0)
        angry = advance_emotion(state, now=300.0)

        disabled = set_chase_enabled(angry, enabled=False)

        self.assertEqual(disabled.mood, PetMood.ANGRY)
        self.assertFalse(should_start_chase(disabled, now=300.0))

    def test_quiet_mode_blocks_inactivity_escalation(self):
        state = PetState.new(now=0.0)
        quiet = set_quiet_mode(state, enabled=True, now=1.0)

        updated = advance_emotion(quiet, now=1000.0)

        self.assertEqual(updated.mood, PetMood.IDLE)
        self.assertFalse(should_start_chase(updated, now=1000.0))

    def test_resting_state_expires_without_becoming_angry(self):
        state = PetState.new(now=0.0)
        resting = start_rest(state, now=10.0, duration_seconds=20.0)

        self.assertTrue(is_resting(resting, now=25.0))
        self.assertEqual(advance_emotion(resting, now=25.0).mood, PetMood.WAITING)

        awake = advance_emotion(resting, now=31.0)

        self.assertFalse(is_resting(awake, now=31.0))
        self.assertEqual(awake.mood, PetMood.IDLE)

    def test_pause_stops_state_progression_and_unpause_wakes_pet(self):
        state = PetState.new(now=0.0)
        paused = set_paused(state, paused=True, now=1.0)

        self.assertTrue(paused.paused)
        self.assertEqual(advance_emotion(paused, now=1000.0), paused)

        awake = set_paused(paused, paused=False, now=2.0)

        self.assertFalse(awake.paused)
        self.assertEqual(awake.mood, PetMood.HAPPY)

    def test_autonomous_action_does_not_reset_user_inactivity_clock(self):
        state = PetState.new(now=0.0)

        self.assertFalse(should_start_autonomous_action(state, now=44.0))
        self.assertTrue(should_start_autonomous_action(state, now=45.0))
        acted = start_autonomous_action(state, now=45.0)

        self.assertEqual(acted.mood, PetMood.HAPPY)
        self.assertEqual(acted.last_interaction_at, 0.0)
        self.assertFalse(should_start_autonomous_action(acted, now=46.0))

    def test_interaction_wakes_pet_from_rest_and_pause(self):
        resting = start_rest(PetState.new(now=0.0), now=10.0, duration_seconds=20.0)
        paused = set_paused(resting, paused=True, now=11.0)

        updated = record_interaction(paused, now=12.0)

        self.assertEqual(updated.mood, PetMood.HAPPY)
        self.assertFalse(updated.paused)
        self.assertIsNone(updated.rest_until)

    def test_autonomous_cooldown_starts_again_after_user_interaction(self):
        acted = start_autonomous_action(PetState.new(now=0.0), now=45.0)
        interacted = record_interaction(acted, now=100.0)
        idle = advance_emotion(interacted, now=101.0)
        self.assertFalse(should_start_autonomous_action(idle, now=101.0))
        self.assertTrue(should_start_autonomous_action(idle, now=145.0))

    def test_leaving_quiet_mode_does_not_immediately_punish_inactivity(self):
        quiet = set_quiet_mode(PetState.new(now=0.0), enabled=True, now=1.0)
        resumed = set_quiet_mode(quiet, enabled=False, now=1000.0)
        self.assertEqual(advance_emotion(resumed, now=1001.0).mood, PetMood.IDLE)

    def test_chase_cooldown_is_measured_from_its_end(self):
        state = PetState(mood=PetMood.CHASE, last_interaction_at=0.0, last_chase_at=300.0)
        finished = finish_poke(state, now=320.0)
        self.assertFalse(should_start_chase(finished, now=395.0))
        self.assertTrue(should_start_chase(finished, now=410.0))

    def test_pausing_keeps_the_current_emotion(self):
        angry = advance_emotion(PetState.new(now=0.0), now=300.0)
        paused = set_paused(angry, paused=True, now=301.0)
        self.assertEqual(paused.mood, PetMood.ANGRY)
        self.assertEqual(advance_emotion(paused, now=1000.0), paused)


if __name__ == "__main__":
    unittest.main()
