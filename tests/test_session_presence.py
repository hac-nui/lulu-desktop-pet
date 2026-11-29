import unittest
from unittest.mock import Mock

from lulu_pet.session_presence import SessionPresence


class SessionPresenceTests(unittest.TestCase):
    def test_probe_is_cached_and_resamples_after_interval(self):
        probe = Mock(side_effect=[True, False, True])
        sensor = SessionPresence(probe)
        self.assertTrue(sensor.available(0))
        self.assertTrue(sensor.available(1))
        self.assertFalse(sensor.available(2))
        self.assertTrue(sensor.available(4))
        self.assertEqual(probe.call_count, 3)

    def test_probe_failure_defers_reminders_conservatively(self):
        sensor = SessionPresence(Mock(side_effect=OSError("unavailable")))
        self.assertFalse(sensor.available(0))
        self.assertFalse(sensor.available(1))
