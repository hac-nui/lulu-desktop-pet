from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.companion import Action, Companion, highfive, meet_palm
from lulu_pet.clip_library import ClipLibrary


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


def visible(image):
    return image.convert("RGBa").tobytes()


class SleepHighfiveClipTests(unittest.TestCase):
    def test_interrupting_descent_unfolds_from_the_last_shown_frame(self):
        animator=self.animator()
        animator.render(("sleep",0),1,"sleep",.36)
        before=animator.dense_token
        self.assertEqual(before[0],"sleep-enter")
        track=animator.interrupted_descent()
        self.assertLess(track.duration,.5)
        animator.render(("idle",0),1.01,"wake",0)
        self.assertEqual(animator.dense_token,before)
        animator.render(("idle",0),1.15,"wake",.14)
        self.assertLess(animator.dense_token[1],before[1])
        animator.render(("idle",0),1.01+track.duration,"wake",track.duration)
        self.assertEqual(animator.dense_token,("sleep-enter",0))

    def animator(self):
        paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob("frame_*.png"))}
        return SpriteAnimator(paths, 0)

    def test_sleep_and_highfive_enter_hold_end_seams_are_exact(self):
        library = ClipLibrary(ASSETS / "clips")
        for before, after in (("sleep-enter", "sleep-loop"), ("sleep-loop", "wake"),
                              ("highfive-enter", "highfive-loop"), ("highfive-loop", "highfive-look"),
                              ("highfive-look", "highfive-close"), ("highfive-loop", "contact")):
            with self.subTest(before=before, after=after):
                self.assertEqual(visible(library.frame(before, 100)), visible(library.frame(after, 0)))
        with Image.open(ASSETS / "idle/frame_001.png") as reference:
            neutral = visible(reference.convert("RGBA"))
        for clip, age in (("sleep-enter", 0), ("highfive-enter", 0), ("wake", 100),
                          ("highfive-close", 100), ("contact", 100)):
            self.assertEqual(visible(library.frame(clip, age)), neutral)

    def test_early_wake_starts_at_the_current_yawn_and_finishes_on_time(self):
        for age in (0.2, 0.7, 1.49, 3.0):
            animator = self.animator()
            before = animator._dense_frame("sleep", age)
            after = animator._dense_frame("wake", 0)
            self.assertEqual(visible(before), visible(after), age)
            end = animator._dense_frame("wake", 1.6)
            self.assertEqual(visible(end), visible(animator.images["idle", 0]))

    def test_early_or_mid_glance_contact_matches_the_current_palm_pose(self):
        for age in (0.45, 0.79, 1.0, 1.9, 2.2, 2.49, 3.0):
            animator = self.animator()
            before = animator._dense_frame("highfive", age)
            after = animator._dense_frame("contact", 0)
            self.assertEqual(visible(before), visible(after), age)
            end = animator._dense_frame("contact", 1.1)
            self.assertEqual(visible(end), visible(animator.images["idle", 0]))

    def test_timeout_lowers_the_hand_and_does_not_accept_an_invisible_palm(self):
        state = highfive(Companion.new(0), 0)
        self.assertEqual(meet_palm(state, 3, 0.28, 0.4).action, Action.CONTACT)
        self.assertEqual(meet_palm(state, 4.5, 0.28, 0.4), state)
        animator = self.animator()
        self.assertEqual(animator._dense_frame("highfive", 4.5).info["lulu_frame"][0], "highfive-close")
        self.assertEqual(visible(animator._dense_frame("highfive", 5)), visible(animator.images["idle", 0]))

    def test_sleep_and_waiting_palm_keep_visible_breathing(self):
        for action, key in (("sleep", ("sleep", 3)), ("highfive", ("highfive", 2))):
            animator = self.animator()
            frames = {visible(animator.render(key, 3 + i / 30, action, 3 + i / 30)) for i in range(15)}
            self.assertGreater(len(frames), 8)
            self.assertFalse(animator.raw_dense)

    def test_authored_palm_is_visible_inside_the_existing_left_hand_region(self):
        frame = ClipLibrary(ASSETS / "clips").frame("highfive-loop", 0)
        self.assertGreaterEqual(frame.getpixel((54, 83))[3], 48)
        self.assertGreater(frame.getpixel((54, 83))[0], 150)
