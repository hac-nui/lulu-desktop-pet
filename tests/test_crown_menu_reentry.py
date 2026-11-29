import unittest
from unittest.mock import patch

import test_desktop_window_v3 as desktop_tests
from lulu_pet.companion import Action, begin


class CrownMenuReentryTests(unittest.TestCase):
    setUp = desktop_tests.DesktopWindowV3Tests.setUp
    tearDown = desktop_tests.DesktopWindowV3Tests.tearDown

    def test_can_select_adjust_while_the_previous_action_is_nodding(self):
        pet = self.window
        pet.companion = begin(pet.companion, Action.NOD, 99.8)
        with patch('time.monotonic',return_value=100):
            pet._show_current_frame()
            pet._hat_from_menu()
        self.assertEqual(pet.companion.action,Action.HAT)
        start = pet.companion.started_at
        with patch('time.monotonic',return_value=100.1):
            pet._hat_from_menu()
        self.assertEqual(pet.companion.started_at,start)
