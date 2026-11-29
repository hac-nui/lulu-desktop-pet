"""Guard the authored frame routing and seams of the repaired gestures."""

from pathlib import Path
from unittest import TestCase

from PIL import Image, ImageChops, ImageFilter

from lulu_pet.clip_library import ClipLibrary


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


def far_matte_count(frame):
    alpha = frame.getchannel("A")
    core = alpha.point(lambda value: 255 if value >= 240 else 0)
    fringe = alpha.point(lambda value: 255 if 96 <= value < 240 else 0)
    outside = ImageChops.subtract(fringe, core.filter(ImageFilter.MaxFilter(5)))
    return outside.histogram()[255]


class GestureArtMotion18Tests(TestCase):
    def setUp(self):
        self.clips = ClipLibrary(ASSETS / "clips")
        self.addCleanup(self.clips.close)

    def frame(self, name, index):
        return self.clips.frame(name, index / self.clips.fps)

    def test_known_matte_and_second_limb_regressions(self):
        cases = {
            "friendly-wave": range(14, 25),
            "act-stow": (15, 16, 17),
            "expression-happy": (11, 57, 58, 59),
            "happy-idle-return-0": (121,),
            "happy-idle-return-1": (1,),
            "happy-idle-return-2": (72,),
            "join-happy-thinking": (16, 17),
            "join-waiting-angry": (3, 10, 17, 24, 31),
            "join-crying-angry": (17,),
            "dance-cheer-short": (4, 8),
        }
        for name, indices in cases.items():
            for index in indices:
                with self.subTest(clip=name, index=index):
                    self.assertLessEqual(far_matte_count(self.frame(name, index)), 5)
        waiting = self.frame("join-waiting-angry", 10).getchannel("A")
        self.assertLess(waiting.crop((45, 124, 54, 133)).getextrema()[1], 96)
        thinking = self.frame("join-happy-thinking", 16).getchannel("A")
        self.assertLess(thinking.crop((147, 145, 153, 152)).getextrema()[1], 96)

    def test_all_return_slots_match_the_painted_start_end_and_page(self):
        with Image.open(ASSETS / "idle/frame_001.png") as image:
            idle = image.convert("RGBa").tobytes()
        reader = ClipLibrary(self.clips.root)
        self.addCleanup(reader.close)
        for chunk in range(3):
            name = f"happy-idle-return-{chunk}"
            spec = reader.specs[name]
            first = spec["first_happy_frame"]
            del spec["pages"]
            for index in range(spec["frames"]):
                page = self.frame(name, index).convert("RGBa").tobytes()
                with self.subTest(clip=name, index=index):
                    atlas = reader.frame(name, index / reader.fps).convert("RGBa").tobytes()
                    self.assertEqual(page, atlas)
                    if index % 8 == 0:
                        happy = self.frame("expression-happy", first + index // 8)
                        self.assertEqual(page, happy.convert("RGBa").tobytes())
                    elif index % 8 == 7:
                        self.assertEqual(page, idle)

    def test_dropped_arm_is_solid_in_every_raised_arm_to_thinking_slot(self):
        for index in (10, 17, 24):
            with self.subTest(index=index):
                arm = self.frame("join-happy-thinking", index).getchannel("A").crop((28, 107, 67, 169))
                gaps = 0
                for y in range(arm.height):
                    row = [value >= 96 for value in arm.crop((0, y, arm.width, y+1)).tobytes()]
                    if any(row):
                        gaps += row[row.index(True):len(row)-row[::-1].index(True)].count(False)
                self.assertLessEqual(gaps, 8)

    def test_sleep_and_drag_share_the_repaired_wake_exposure(self):
        for index in range(32):
            with self.subTest(index=index):
                self.assertEqual(self.frame("wake", index).convert("RGBa").tobytes(),
                                 self.frame("rise-to-hand", index).convert("RGBa").tobytes())
