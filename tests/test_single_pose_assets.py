import json
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image, ImageChops

from lulu_pet.clip_library import ClipLibrary


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "lulu"
CLIPS = ASSETS / "clips"
FPS = 30


def visible(image):
    return image.convert("RGBa").tobytes()


class SinglePoseAssetTests(unittest.TestCase):
    def setUp(self):
        self.library = ClipLibrary(CLIPS, cache_limit=4)
        with Image.open(ASSETS / "idle/frame_001.png") as idle:
            self.idle = visible(idle.convert("RGBA"))

    def at(self, name, index):
        return self.library.frame(name, index / FPS)

    def test_brush_uses_one_moving_body_and_shares_its_exact_anchors(self):
        brush = [self.at("brush", i) for i in range(24)]
        self.assertEqual(visible(self.at("pet-enter", 0)), self.idle)
        self.assertEqual(visible(self.at("pet-enter", 17)), visible(brush[0]))
        self.assertEqual(visible(self.at("pet-loop", 8)), visible(brush[8]))
        self.assertEqual(visible(brush[0]), visible(brush[-1]))
        self.assertEqual(visible(self.at("pet-exit", 0)), visible(brush[-1]))
        self.assertEqual(visible(self.at("brush-exit", 0)), visible(brush[8]))
        self.assertEqual(visible(self.at("brush-exit", 44)), self.idle)
        release = [self.at("brush-exit", i) for i in range(45)]
        stance = release[-1].crop((0, 163, 192, 208)).convert("RGBa")
        for frame in brush + release:
            feet = frame.crop((0, 163, 192, 208)).convert("RGBa")
            self.assertEqual(feet.getchannel("a").tobytes(), stance.getchannel("a").tobytes())
            for actual, original in zip(feet.split()[:3], stance.split()[:3]):
                self.assertLessEqual(ImageChops.difference(actual, original).getextrema()[1], 1)

        wrist_box = (124, 111, 159, 160)
        for frames in (brush, release):
            wrists = [frame.crop(wrist_box).convert("RGBa") for frame in frames]
            widths = [wrist.getchannel("a").point(lambda a: int(a >= 128)).getbbox()[2] for wrist in wrists]
            self.assertGreaterEqual(max(widths) - min(widths), 4)
            for before, after in zip(wrists, wrists[1:]):
                delta = sum(abs(a - b) for a, b in zip(before.tobytes(), after.tobytes())) / len(before.tobytes())
                self.assertLess(delta, 5, "The right wrist must move through the join without a seam jump")
        self.assertGreaterEqual(len({visible(frame.crop(wrist_box)) for frame in release[:29]}), 24)
        self.assertGreaterEqual(len(set(map(visible, brush))), 22)

    def test_expression_joins_keep_both_original_pose_endpoints(self):
        pairs = [(name, spec) for name, spec in self.library.specs.items() if name.startswith("join-")]
        self.assertEqual(len(pairs), 42)
        for name, spec in pairs:
            source, destination = name.split("-")[1:]
            before, after = "expression-" + source, "expression-" + destination
            with self.subTest(clip=name):
                self.assertEqual(spec["frames"], 35)
                self.assertNotEqual(spec["file"], spec["fallback_file"])
                for bank in range(5):
                    index = round(bank * (self.library.count(before) - 1) / 4)
                    self.assertEqual(visible(self.at(name, bank * 7)), visible(self.at(before, index)))
                    self.assertEqual(visible(self.at(name, bank * 7 + 6)), visible(self.at(after, 0)))

    def test_paged_cuddle_matches_the_atlas_and_keeps_each_release_pose(self):
        spec = self.library.specs["cuddle-join"]
        atlas = self.library._decode("cuddle-join", spec["file"], spec["frames"])
        for index in range(36):
            with self.subTest(release_pose=index):
                self.assertEqual(visible(self.at("cuddle-join", index * 4)), visible(self.at("touch-relax-enter", index)))
                self.assertEqual(visible(self.at("cuddle-join", index * 4 + 3)), visible(self.at("touch-nuzzle", 3)))
                for step in (1, 2):
                    self.assertEqual(visible(self.at("cuddle-join", index * 4 + step)), visible(atlas[index * 4 + step]))

    def test_missing_rebuilt_assets_fall_back_to_the_original_files(self):
        for name, index in (("brush", 8), ("brush-exit", 9),
                            ("cuddle-join", 45), ("join-happy-crying", 17)):
            with self.subTest(clip=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                spec = self.library.specs[name]
                original = spec["fallback_file"]
                manifest = {"version": 1, "fps": FPS, "size": [192, 208], "columns": 8,
                            "clips": {name: spec}}
                (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                shutil.copyfile(CLIPS / original, root / original)
                library = ClipLibrary(root)
                with self.assertLogs("lulu_pet.clip_library", level="WARNING"):
                    recovered = library.frame(name, index / FPS)
                previous = self.library._decode(name, original, spec["frames"])[index]
                self.assertEqual(visible(recovered), visible(previous))
                self.assertEqual(recovered.info["lulu_frame"], (name, index))
