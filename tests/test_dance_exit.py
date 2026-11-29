from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.dance import DanceExit, FRONT_LANDINGS, SETTLE_CLIP, SETTLE_FRAMES, settle_slot


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


def pixels(image):
    return image.convert("RGBa").tobytes()


class DanceExitTests(unittest.TestCase):
    def test_atlas_joins_every_landing_to_exact_idle_at_both_densities(self):
        library = ClipLibrary(ASSETS / "clips")
        with Image.open(ASSETS / "idle/frame_001.png") as image:
            idle = image.convert("RGBA")
        doubled_idle = idle.resize((384, 416), Image.Resampling.LANCZOS)
        starts = [(clip, i) for clip in ("dance-routine", "dance-routine-clap") for i in FRONT_LANDINGS]
        starts.extend(("dance-outro", i) for i in (0, 17))
        shadow = library.specs[SETTLE_CLIP]["dance_shadow"]
        for clip, index in starts:
            with self.subTest(clip=clip, index=index):
                first = settle_slot(clip, index) * SETTLE_FRAMES
                last = first + SETTLE_FRAMES - 1
                self.assertEqual(pixels(library.frame(SETTLE_CLIP, first / 30)),
                                 pixels(library.frame(clip, index / 30)))
                self.assertEqual(pixels(library.detail_frame((SETTLE_CLIP, first))),
                                 pixels(library.detail_frame((clip, index))))
                self.assertEqual(pixels(library.frame(SETTLE_CLIP, last / 30)), pixels(idle))
                self.assertEqual(pixels(library.detail_frame((SETTLE_CLIP, last))), pixels(doubled_idle))
                self.assertEqual(shadow[first], library.specs[clip]["dance_shadow"][index])
                self.assertEqual(shadow[last], [0, 16])

    def test_clap_turn_returns_to_regular_at_the_same_beat_boundary(self):
        source = "dance-routine-clap"
        for first, landing, direction in ((32, 22, -1), (42, 92, 1), (55, 92, 1)):
            with self.subTest(first=first):
                turn = DanceExit(source, first, landing, 0)
                poses = [turn.pose(step * turn.turn_seconds / 100) for step in range(100)]
                self.assertEqual(poses[0], (source, first))
                self.assertLess(turn.duration, .75)
                self.assertTrue(all(direction * (b[1] - a[1]) >= 0 for a, b in zip(poses, poses[1:])))
                self.assertEqual(poses[-1][0], "dance-routine")
                self.assertEqual(turn.pose(turn.duration), (SETTLE_CLIP, SETTLE_FRAMES - 1))

    def test_late_paint_presents_idle_before_releasing_the_next_action_clock(self):
        animator = SpriteAnimator({"idle": [ASSETS / "idle/frame_001.png"]}, 100)
        animator.render(("idle", 0), 100, "dance-routine", 42 / 30)
        animator.finish_ground(100)
        self.assertEqual(animator.render(("idle", 0), 100, "feed").info["lulu_frame"], ("dance-routine", 42))
        finish = animator.exit_finishes_at
        animator.finish_ground(100.05)
        self.assertEqual(animator.exit_finishes_at, finish)
        late = finish + .17
        self.assertGreater(animator.finish_reaction_before("feed", late, None), late)
        endpoint = animator.render(("idle", 0), late, "feed", .4)
        self.assertEqual(pixels(endpoint), pixels(animator.images["idle", 0]))
        next_paint = late + 1 / 30
        self.assertEqual(animator.finish_reaction_before("feed", next_paint, endpoint), next_paint)
        self.assertFalse(animator.exit_segments)
        first = animator.render(("idle", 0), next_paint, "feed")
        self.assertEqual(first.info["lulu_frame"], ("feed-open", 0))
