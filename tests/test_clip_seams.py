from pathlib import Path
import unittest
from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary


ASSETS=Path(__file__).resolve().parents[1]/"assets/lulu"


def visible(image):
    return image.convert("RGBa").tobytes()


class ClipSeamTests(unittest.TestCase):
    def test_cup_story_joins_and_interruption_start_at_the_current_frame(self):
        library = ClipLibrary(ASSETS / "clips")
        anchor = visible(library.frame("rest-cup-hold", 0))
        self.assertEqual(visible(library.frame("story-cup-steady", 0)), anchor)
        self.assertEqual(visible(library.frame("story-cup-steady", 100)), anchor)
        for age in (0.1, 1.1, 2.2):
            animator = self.animator()
            before = animator._dense_frame("story-cup-steady", age)
            animator.dense_token = before.info["lulu_frame"]
            animator.finish_ground(100)
            self.assertTrue(animator.exit_segments)
            self.assertEqual(visible(animator._exit_frame(100)), visible(before))

    def test_cup_exit_owns_the_painted_frame_until_the_next_action_can_start(self):
        animator = self.animator()
        start = 100.0
        cup = animator.render(("idle", 0), start, "story-cup-enter", .73)
        animator.finish_ground(start)
        due = animator.exit_finishes_at
        self.assertEqual(animator.finish_reaction_before("wrong_item", start, cup), due)
        outgoing = animator.render(("idle", 0), start, "wrong_item", 0, prop=1, head_offset=2)
        self.assertEqual(visible(outgoing), visible(cup))
        self.assertEqual(animator.last_action, "story-cup-enter")
        # A tardy paint must still expose the terminal pose.
        late = due + .08
        reopen = animator.finish_reaction_before("wrong_item", late, outgoing)
        endpoint = animator.render(("idle", 0), late, "wrong_item", 0, prop=1)
        self.assertEqual(animator.dense_token, ("rest-cup-enter", 0))
        self.assertEqual(animator.finish_reaction_before("wrong_item", reopen, endpoint), reopen)
        animator.render(("idle", 0), reopen, "wrong_item", 0, prop=1)
        self.assertEqual(animator.dense_token, ("act-wrong_item", 0))

    def test_happy_arm_uses_the_existing_return_when_interrupted(self):
        animator = self.animator()
        shown = animator.clips.frame("expression-happy", 30 / animator.clips.fps)
        animator.dense_token = shown.info["lulu_frame"]
        animator.last_action = "expression-happy"
        now = 100
        end = animator.finish_reaction_before("pet", now, shown)
        self.assertAlmostEqual(end - now, 7 / animator.clips.fps)
        self.assertEqual(visible(animator.render(("idle", 0), now, "pet")), visible(shown))
        animator.render(("idle", 0), now + .14, "pet")
        self.assertTrue(animator.dense_token[0].startswith("happy-idle-return-"))
        self.assertEqual(animator.last_action, "expression-happy")

    def animator(self):
        paths={p.name:sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
               if p.is_dir() and any(p.glob("frame_*.png"))}
        return SpriteAnimator(paths,0)

    def test_authored_start_loop_end_boundaries_have_identical_visible_pixels(self):
        library=ClipLibrary(ASSETS/"clips")
        for before,after in (("pet-enter","pet-loop"),("pet-loop","pet-exit"),
                             ("lift-enter","lift-loop"),("lift-loop","land"),
                             ("pickup","carry"),("carry","deliver"),("deliver","fetch-end")):
            with self.subTest(before=before,after=after):
                self.assertEqual(visible(library.frame(before,100)),visible(library.frame(after,0)))

    def test_dense_families_enter_and_exit_at_the_canonical_idle(self):
        library=ClipLibrary(ASSETS/"clips")
        with Image.open(ASSETS/"idle/frame_001.png") as image:
            reference=visible(image.convert("RGBA"))
        for name,age in (("pet-enter",0),("pet-exit",100),("lift-enter",0),("land",100),
                         ("pickup",0),("fetch-end",100)):
            with self.subTest(name=name):self.assertEqual(visible(library.frame(name,age)),reference)

    def test_releasing_at_any_loop_phase_starts_at_the_current_pose(self):
        for age in (0.2,0.8,1.0,1.23,1.55):
            animator=self.animator()
            before=animator._dense_frame("pet",age)
            released=animator._dense_frame("release",0)
            self.assertEqual(visible(before),visible(released),age)

    def test_stopping_carrying_and_fetch_outro_start_from_the_current_pose(self):
        animator=self.animator()
        carried=animator._dense_frame("carry",0.35)
        offered=animator._dense_frame("deliver",0)
        self.assertEqual(visible(carried),visible(offered))
        offered=animator._dense_frame("deliver",2)
        outro=animator._dense_frame("nod",0)
        self.assertIsNotNone(outro)
        self.assertEqual(visible(offered),visible(outro))
