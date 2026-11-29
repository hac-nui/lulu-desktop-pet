from pathlib import Path
import unittest
from unittest.mock import patch

from lulu_pet.clip_library import ClipLibrary
from lulu_pet.companion import Action, advance
from lulu_pet.reminder_window import reminder_label
import test_life_controller as controller_tests
import test_clip_seams as seam_tests


class DrinkResponseTests(unittest.TestCase):
    setUp = controller_tests.LifeControllerTests.setUp
    tearDown = controller_tests.LifeControllerTests.tearDown
    prepare = controller_tests.LifeControllerTests.prepare
    tick = controller_tests.LifeControllerTests.tick
    offer = controller_tests.LifeControllerTests.offer

    def test_water_done_waits_for_other_rows_then_replies_with_cup(self):
        life = self.offer()
        with patch("lulu_pet.life_controller.time.monotonic", return_value=63):
            self.assertTrue(life.respond("water", "done", life.model.offer_token))
            self.assertEqual(self.window.companion.action, Action.WATER_OFFER)
            self.assertEqual(life.model.pending, ("toilet",))
            self.assertTrue(life.respond("toilet", "skip", life.model.offer_token))
        self.assertEqual(self.window.companion.action, Action.WATER_THANKS)
        self.assertEqual(advance(self.window.companion, 64.41).action, Action.REST_CLOSE)
        self.assertEqual(advance(self.window.companion, 65.31).action, Action.NONE)

    def test_every_third_water_confirmation_sips_then_puts_cup_away(self):
        life = self.offer()
        life.water_replies = 2
        with patch("lulu_pet.life_controller.time.monotonic", return_value=63):
            life.respond("toilet", "later", life.model.offer_token)
            life.respond("water", "done", life.model.offer_token)
        self.assertEqual(self.window.companion.action, Action.WATER_SIP)
        self.assertEqual(advance(self.window.companion, 66.01).action, Action.REST_CLOSE)
        self.assertEqual(advance(self.window.companion, 66.91).action, Action.NONE)

    def test_ignored_and_postponed_water_never_play_confirmation(self):
        life = self.offer()
        with patch("lulu_pet.life_controller.time.monotonic", return_value=63):
            life.respond("toilet", "later", life.model.offer_token)
            life.respond("water", "later", life.model.offer_token)
        self.assertEqual(self.window.companion.action, Action.REST_CLOSE)
        self.assertEqual(life.water_replies, 0)

    def test_manual_interaction_exits_current_sip_pose(self):
        life = self.offer()
        life.water_replies = 2
        with patch("lulu_pet.life_controller.time.monotonic", return_value=63):
            life.respond("toilet", "skip", life.model.offer_token)
            life.respond("water", "done", life.model.offer_token)
        self.window.animator.render(("idle", 0), 64, Action.WATER_SIP.value, 1)
        before = self.window.animator.dense_token
        life.on_manual_interaction(64)
        self.assertEqual(self.window.companion.action, Action.NONE)
        self.assertEqual(self.window.animator.exit_segments[0][:2], before)
        self.assertEqual(self.window.animator.exit_segments[-1][0], "rest-cup-close")


class DrinkArtTests(unittest.TestCase):
    def test_exact_cup_joins_and_finite_dense_actions(self):
        library = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        cup = seam_tests.visible(library.frame("rest-cup-hold", 0))
        animator = seam_tests.ClipSeamTests().animator()
        for name, duration in (("drink-thanks", 1.4), ("drink-sip", 3.0)):
            self.assertEqual(seam_tests.visible(library.frame(name, 0)), cup)
            self.assertEqual(seam_tests.visible(library.frame(name, 100)), cup)
            self.assertEqual(animator._dense_frame(name, duration/2).info["lulu_frame"][0], name)
        self.assertEqual(seam_tests.visible(library.frame("rest-cup-close", 0)), cup)

    def test_short_copy_rotates_but_private_copy_never_names_toilet(self):
        for kind in ("water", "toilet", "rest"):
            self.assertEqual(len({reminder_label(kind, variant=i) for i in range(3)}), 3)
        for i in range(6):
            self.assertNotIn("洗手间", reminder_label("toilet", True, i))
