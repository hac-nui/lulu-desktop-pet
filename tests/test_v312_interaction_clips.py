import json
from pathlib import Path
import shutil
import tempfile
import unittest

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.companion import Action, DURATIONS
from lulu_pet.motion_feel import LiveTouch, LiveTouchPose
from lulu_pet.touch_nuzzle_track import RIGHT_NUZZLE


LULU = Path(__file__).resolve().parents[1] / "assets" / "lulu"


def visible(frame):
    return frame.convert("RGBa").tobytes()


class InteractionClipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = {directory.name: files for directory in LULU.iterdir() if directory.is_dir()
                 if (files := sorted(directory.glob("frame_*.png")))}
        cls.paths = paths

    def test_replaced_clips_keep_the_presentation_api_and_existing_seams(self):
        animator = SpriteAnimator(self.paths, 0)
        library = animator.clips
        for name, count in (("land", 18), ("drink-sip", 90)):
            with self.subTest(name=name):
                spec = library.specs[name]
                self.assertEqual(spec["frames"], count)
                self.assertNotEqual(spec["file"], spec["fallback_file"])
                original = library._decode(name, spec["fallback_file"], count)
                for seek, index in ((0, 0), (99, count - 1)):
                    frame = library.frame(name, seek)
                    self.assertEqual(frame.info["lulu_frame"], (name, index))
                    self.assertEqual(visible(frame), visible(original[index]))
                preferred = [library.frame(name, i / 30) for i in range(count)]
                self.assertTrue(any(visible(c) != visible(b) for c, b in zip(preferred, original)))
        self.assertEqual(animator._dense_frame("feed", 4.5).info["lulu_frame"], ("feed-close", 15))
        self.assertEqual(animator._dense_frame("drink-sip", 1).info["lulu_frame"], ("drink-sip", 30))

    def test_unavailable_preferred_atlas_uses_the_original(self):
        example = ClipLibrary(LULU / "clips")
        name = "land"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = json.loads((LULU / "clips" / "manifest.json").read_text(encoding="utf-8"))
            manifest["clips"] = {name: manifest["clips"][name]}
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            fallback = manifest["clips"][name]["fallback_file"]
            shutil.copyfile(LULU / "clips" / fallback, root / fallback)
            library = ClipLibrary(root)
            with self.assertLogs("lulu_pet.clip_library", level="WARNING"):
                result = library.frame(name, 10 / 30)
            original = example._decode(name, fallback, 18)
            self.assertEqual(visible(result), visible(original[10]))
            self.assertEqual(result.info["lulu_frame"], (name, 10))

    def test_brush_exit_connects_from_the_current_loop_and_uses_the_real_repair(self):
        animator = SpriteAnimator(self.paths, 0)
        before = animator._dense_frame("brush", .98)
        animator.dense_token = before.info["lulu_frame"]
        exit_start = animator._dense_frame("brush-exit", 0)
        self.assertEqual(visible(before), visible(exit_start))
        exit_middle = animator._dense_frame("brush-exit", 0.65)
        self.assertEqual(exit_middle.info["lulu_frame"][0], "brush-exit")
        join = animator.clips.frame("brush-exit", 0)
        self.assertEqual(visible(exit_middle.crop((0, 163, 192, 208))), visible(join.crop((0, 163, 192, 208))))
        self.assertNotEqual(visible(exit_middle.crop((124, 132, 159, 160))), visible(join.crop((124, 132, 159, 160))))
        self.assertEqual(animator._dense_frame("brush-exit", animator.brush_release_duration(before.info["lulu_frame"])).info["lulu_frame"], ("brush-exit", 44))

    def test_look_far_returns_to_neutral_and_can_repeat_during_the_prompt(self):
        animator = SpriteAnimator(self.paths, 0)
        first = animator._dense_frame(Action.LOOK_FAR_OFFER.value, 0)
        peak = animator._dense_frame(Action.LOOK_FAR_OFFER.value, 1.2)
        final = animator._dense_frame(Action.LOOK_FAR_OFFER.value, 2)
        hold = animator._dense_frame(Action.LOOK_FAR_OFFER.value, DURATIONS[Action.LOOK_FAR_OFFER] - 1)
        self.assertEqual(visible(first), visible(animator.images["idle", 0]))
        self.assertEqual(visible(first), visible(final))
        self.assertNotEqual(visible(peak), visible(final))
        self.assertEqual(final.info["lulu_frame"], ("look-far", 59))
        self.assertNotEqual(visible(final), visible(hold))
        animator.dense_token = hold.info["lulu_frame"]
        animator.finish_ground(4)
        self.assertEqual(visible(animator._exit_frame(4)), visible(hold))


class SampledNuzzleTests(unittest.TestCase):
    def test_contact_pose_remains_interruptible_during_the_single_rightward_beat(self):
        live = LiveTouch()
        live.begin(2.0, 96, 74)
        held = LiveTouchPose(.93, .5, 1.0)
        live.pose = held
        live.end(3.0, 1.5, nuzzle=True)
        self.assertEqual(live.sample(3.0), held)
        offsets = []
        for i in range(len(RIGHT_NUZZLE) - 1):
            scale = i / (len(RIGHT_NUZZLE) - 1)
            pose = live.sample(3.0 + 1.5 * scale)
            remainder = 1 - scale * scale * (3 - 2 * scale)
            offsets.append(round(pose.x - held.x * remainder, 5))
            self.assertAlmostEqual(offsets[-1], 3.6 * RIGHT_NUZZLE[i], places=4)
        self.assertGreater(max(offsets), 3.5)
        peak = offsets.index(max(offsets))
        self.assertEqual(offsets[:peak], sorted(offsets[:peak]))
        self.assertEqual(offsets[peak:], sorted(offsets[peak:], reverse=True))
        displayed = live.sample(4.04)
        live.begin(4.04, 105, 74)
        self.assertEqual(live.sample(4.04), displayed)
        live.end(4.08, LiveTouch.LIFT_BLEND, lifted=True)
        self.assertEqual(live.sample(4.08), displayed)
        self.assertIsNone(live.sample(4.30))
