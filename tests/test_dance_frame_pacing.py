from dataclasses import replace
import unittest
from unittest.mock import Mock, patch
from lulu_pet.companion import Action, begin
from lulu_pet.fetch_game import FetchGame, FetchPhase
import test_work_touch_preview as fixture

class DanceFramePacingTests(unittest.TestCase):
    setUp=fixture.WorkTouchPreviewTests.setUp

    def test_timer_follows_visible_dance_and_feed_and_respects_reduced_motion(self):
        pet=self.pet
        with patch.object(pet.interaction_timer,"set_active") as timer, patch.object(pet,"_schedule_frame"), \
                patch.object(pet,"_show_current_frame"), patch.object(pet.root,"winfo_viewable",return_value=True):
            for action,reduced,wanted in ((Action.DANCE,False,True),(Action.DANCE,True,False),
                                          (Action.FEED,False,True),(Action.FEED,True,False),
                                          (Action.FULL,False,True),(Action.FULL,True,False),
                                          (Action.NONE,False,False)):
                pet.preferences=replace(pet.preferences,behavior=replace(pet.preferences.behavior,reduced_motion=reduced))
                pet.companion=begin(pet.companion,action,100)
                pet._advance_frame()
                self.assertEqual(timer.call_args.args,(wanted,))

    def test_running_timer_ends_when_the_ball_is_ready_or_motion_is_reduced(self):
        pet = self.pet
        game = Mock(spec=FetchGame)
        game.mode = "basket"
        pet.fetch_game = game
        with patch.object(pet.interaction_timer, "set_active") as timer, patch.object(pet, "_schedule_frame"), \
                patch.object(pet, "_show_current_frame"), patch.object(pet.root, "winfo_viewable", return_value=True):
            for mode in ("basket","fetch"):
                game.mode = mode
                for phase, reduced, expected in ((FetchPhase.CHASE, False, True), (FetchPhase.CARRY, False, True),
                                                 (FetchPhase.CHASE, True, False), (FetchPhase.READY, False, False)):
                    with self.subTest(mode=mode, phase=phase, reduced=reduced):
                        game.phase = phase
                        pet.preferences = replace(pet.preferences, behavior=replace(
                            pet.preferences.behavior, reduced_motion=reduced))
                        pet._advance_frame()
                        self.assertEqual(timer.call_args.args, (expected,))
