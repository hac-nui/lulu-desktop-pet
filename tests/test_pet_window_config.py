import unittest

from lulu_pet.pet_window import REQUIRED_STATES, TRANSPARENT_COLOR


class PetWindowConfigTests(unittest.TestCase):
    def test_transparent_color_is_light_to_avoid_dark_alpha_fringe(self):
        red = int(TRANSPARENT_COLOR[1:3], 16)
        green = int(TRANSPARENT_COLOR[3:5], 16)
        blue = int(TRANSPARENT_COLOR[5:7], 16)

        self.assertGreater((red + green + blue) / 3, 220)
        self.assertNotEqual(TRANSPARENT_COLOR.lower(), "#ffffff")

    def test_all_existing_interaction_states_are_loaded(self):
        self.assertEqual(
            REQUIRED_STATES,
            [
                "idle",
                "waiting",
                "crying",
                "angry",
                "chase",
                "poke",
                "happy",
                "talking",
                "thinking",
                "failed",
            ],
        )


if __name__ == "__main__":
    unittest.main()
