import unittest

from lulu_pet.interaction import HitZone, hit_zone


class InteractionTests(unittest.TestCase):
    def test_hit_zone_identifies_head_body_and_pouch(self):
        self.assertEqual(hit_zone(96, 30, 192, 208), HitZone.HEAD)
        self.assertEqual(hit_zone(150, 100, 192, 208), HitZone.BODY)
        self.assertEqual(hit_zone(55, 145, 192, 208), HitZone.POUCH)

    def test_hit_zone_rejects_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            hit_zone(0, 0, 0, 208)


if __name__ == "__main__":
    unittest.main()
