from pathlib import Path
import sys
import unittest

from PIL import Image


TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from build_continuous_clips import remove_blue_spill


class ArtDespillTests(unittest.TestCase):
    def test_opt_in_blue_matte_cleanup_preserves_alpha_iris_white_and_pink(self):
        frame = Image.new("RGBA", (192, 208))
        samples = {(45, 120): (180, 120, 200, 255), (96, 65): (80, 90, 160, 255),
                   (65, 145): (255, 255, 255, 255), (96, 105): (220, 80, 120, 255),
                   (150, 125): (180, 120, 200, 0)}
        for point, color in samples.items():
            frame.putpixel(point, color)
        result = remove_blue_spill(frame)
        self.assertEqual(result.getpixel((45, 120)), (180, 120, 36, 255))
        for point in samples.keys() - {(45, 120)}:
            self.assertEqual(result.getpixel(point), samples[point])
        self.assertEqual(frame.getchannel("A").tobytes(), result.getchannel("A").tobytes())
