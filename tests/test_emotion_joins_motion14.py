"""Regress the visible path of the two rebuilt happy joins."""

from pathlib import Path
from statistics import mean
import unittest

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "lulu"
HAPPY_ANCHORS = (0, 18, 36, 53, 71)
FPS = 30


class EmotionJoinsMotion14Tests(unittest.TestCase):
    def test_waiting_strap_keeps_its_diagonal_as_the_paws_close(self):
        library = ClipLibrary(ASSETS / "clips")
        for bank in range(len(HAPPY_ANCHORS)):
            line_before = None
            for index in range(7):
                with self.subTest(bank=bank, index=index):
                    image = library.frame("join-happy-waiting", (bank * 7 + index) / FPS)
                    line = []
                    for x in (92, 97, 102, 107, 112, 117, 122):
                        strap_y = []
                        for y in range(108, 146):
                            r, g, b, _ = image.getpixel((x, y))
                            if r - g < 32 and g - b > 30 and b > 68 and g > 140:
                                strap_y.append(y)
                        self.assertTrue(strap_y, "The exposed strap must stay continuous across the chest")
                        line.append(mean(strap_y))
                    self.assertTrue(all(a > b for a, b in zip(line, line[1:])))
                    if line_before is not None:
                        self.assertLessEqual(max(abs(a - b) for a, b in zip(line_before, line)), 3)
                    line_before = line

    def test_crying_lowers_raised_wrist_outside_the_cheek(self):
        library = ClipLibrary(ASSETS / "clips")
        for bank in (1, 2, 3):
            with self.subTest(bank=bank):
                def wrist_x(index):
                    frame = library.frame("join-happy-crying", (bank * 7 + index) / FPS)
                    left = frame.getchannel("A").point(lambda alpha: 255 if alpha >= 180 else 0)
                    return left.crop((22, 80, 55, 155)).getbbox()[0]

                self.assertLessEqual(wrist_x(2), wrist_x(0) - 4)
                self.assertLess(wrist_x(2), wrist_x(3))
                self.assertLess(wrist_x(3), wrist_x(4))
                self.assertLess(wrist_x(4), wrist_x(5))
                self.assertLessEqual(wrist_x(5), wrist_x(6))

    def test_player_keeps_the_painted_frame_during_both_interruptions(self):
        paths = {directory.name: sorted(directory.glob("frame_*.png"))
                 for directory in ASSETS.iterdir() if any(directory.glob("frame_*.png"))}
        for before, after in (("waiting", "crying"), ("crying", "waiting")):
            with self.subTest(before=before, after=after):
                actor = SpriteAnimator(paths, 0)
                happy_at = 100
                join_at = happy_at + (8 + HAPPY_ANCHORS[1]) / FPS + .001
                actor.render(("idle", 0), happy_at, "expression-happy", 0)
                happy = actor.render(("idle", 0), join_at, "expression-happy", 0)
                self.assertEqual(actor.dense_token, ("expression-happy", 18))
                first = actor.render(("idle", 0), join_at, "expression-" + before, 0)
                self.assertEqual(actor.dense_token, ("join-happy-" + before, 7))
                self.assertEqual(first.tobytes(), happy.tobytes())
                interrupt_at = join_at + .071
                rendered = actor.render(("idle", 0), interrupt_at, "expression-" + before, 0)
                old_token = actor.dense_token
                self.assertEqual(old_token, ("join-happy-" + before, 9))
                interruption = actor.render(("idle", 0), interrupt_at, "expression-" + after, 0)
                self.assertEqual(actor.dense_token, old_token)
                self.assertEqual(interruption.tobytes(), rendered.tobytes())
                actor.render(("idle", 0), interrupt_at + 4 / 45 + .001, "expression-" + after, 0)
                self.assertEqual(actor.dense_token, (f"join-{before}-{after}", 0))
                actor.render(("idle", 0), interrupt_at + .35, "expression-" + after, 0)
                self.assertEqual(actor.dense_token[0], "expression-" + after)
