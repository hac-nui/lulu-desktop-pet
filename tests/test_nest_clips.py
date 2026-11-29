from pathlib import Path
import unittest

from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.interaction import HitZone, hit_zone, is_hat


ASSETS = Path(__file__).resolve().parents[1] / "assets/lulu"


class NestClipTests(unittest.TestCase):
    def make_animator(self):
        animator = SpriteAnimator({"idle": sorted((ASSETS / "idle").glob("frame_*.png"))}, 0)
        self.addCleanup(animator.clips.close)
        return animator

    def test_open_settle_lift_uses_only_awake_unbraced_frames(self):
        for index in (0, 14, 26, 39, 40, 41):
            with self.subTest(index=index):
                animator = self.make_animator()
                animator.dense_token = ("nest-settle", index)
                animator.last_action = "sleep"
                first = animator._dense_frame("lift", 0)
                self.assertEqual(first.info["lulu_frame"], ("nest-settle", index))
                self.assertLessEqual(animator._bridge_duration(), .30)
                tokens = [animator._lift_frame(step / 60).info["lulu_frame"] for step in range(1, 21)]
                self.assertTrue(all(name in {"nest-settle", "nest-enter", "lift-enter"} for name, _ in tokens))
                self.assertTrue(all(frame <= index for name, frame in tokens if name == "nest-settle"))
                self.assertIn(("nest-enter", 0), tokens)
                self.assertEqual(tokens[-1][0], "lift-enter")

    def test_closed_nest_lift_uses_the_seated_wake_without_ground_bracing(self):
        for name, index in (("nest-settle", 65), ("nest-loop", 3), ("nest-doze", 18)):
            with self.subTest(name=name, index=index):
                animator = self.make_animator()
                animator.dense_token = name, index
                animator.last_action = "sleep"
                self.assertEqual(animator._dense_frame("lift", 0).info["lulu_frame"], (name, index))
                tokens = [animator._lift_frame(step / 60).info["lulu_frame"] for step in range(1, 22)]
                alert = animator.clips.specs["nest-wake"]["alert_frame"]
                self.assertIn(("nest-wake", alert), tokens)
                self.assertTrue(all(frame <= alert for clip, frame in tokens if clip == "nest-wake"))
                self.assertIn(("nest-enter", 0), tokens)
                self.assertEqual(tokens[-1][0], "lift-enter")

    def test_click_wake_uses_the_last_open_frames_and_completes_closed_tail(self):
        animator = self.make_animator()
        for index in (40, 41, 42, 65):
            with self.subTest(index=index):
                animator.dense_token = ("nest-settle", index)
                duration = animator.prepare_nest_exit(5.)
                self.assertEqual(animator._exit_frame(5.).info["lulu_frame"], ("nest-settle", index))
                endpoint = animator._exit_frame(5. + duration + 1e-6).info["lulu_frame"]
                if index <= 41:
                    self.assertEqual(endpoint, ("nest-settle", 26))
                    self.assertEqual(animator.nest_wake_first, animator.clips.specs["nest-wake"]["alert_frame"])
                    self.assertLessEqual(duration, .14)
                else:
                    self.assertEqual(endpoint, ("nest-settle", animator.clips.count("nest-settle") - 1))
                    self.assertEqual(animator.nest_wake_first, 0)

    def test_wake_head_speed_and_cushion_contact(self):
        library = ClipLibrary(ASSETS / "clips")
        self.addCleanup(library.close)
        frames = [library.detail_frame(("nest-wake", index))
                  for index in range(library.count("nest-wake"))]
        alpha = [frame.getchannel("A").point(lambda value: 255 if value >= 96 else 0) for frame in frames]
        tops = [channel.getbbox()[1] for channel in alpha]
        self.assertLessEqual(max(abs(y - previous) for previous, y in zip(tops, tops[1:])), 15)
        with Image.open(ASSETS / "nest/cushion.png") as source:
            cushion = source.convert("RGBA").resize((320, 48), Image.Resampling.LANCZOS)
        for index in range(13, 22):
            with self.subTest(frame=index):
                contacts = []
                for left, right in ((104, 124), (136, 167), (202, 236), (252, 268)):
                    y = alpha[index].crop((left, 350, right, 390)).getbbox()[3] + 349
                    xs = [x for x in range(left, right) if alpha[index].getpixel((x, y))]
                    self.assertGreaterEqual(cushion.getpixel((xs[len(xs) // 2] - 32, y - 350))[3], 240)
                    contacts.append(y)
                rear_left, front_left, front_right, rear_right = contacts
                self.assertLess(rear_left, front_left)
                self.assertLess(rear_right, front_right)
                self.assertLessEqual(abs(front_left - front_right), 2)

    def test_seated_pickup_and_early_release_start_at_the_visible_pose(self):
        paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob("frame_*.png"))}
        for name, index in (("nest-enter", 12), ("nest-loop", 0), ("nest-wake", 15),
                            ("nest-settle", 37), ("nest-doze", 18)):
            for release_age in (0.1, 0.55):
                with self.subTest(name=name, release=release_age):
                    animator = SpriteAnimator(paths, 0)
                    before = animator.clips.frame(name, index / 30)
                    animator.dense_token = (name, index)
                    animator.last_action = "sleep" if name != "nest-wake" else "wake"
                    lifted = animator._dense_frame("lift", 0)
                    self.assertEqual(before.convert("RGBa").tobytes(), lifted.convert("RGBa").tobytes())
                    before = animator._dense_frame("lift", release_age)
                    after = animator._dense_frame("land", 0)
                    self.assertEqual(before.convert("RGBa").tobytes(), after.convert("RGBa").tobytes())
                    end = animator._dense_frame("land", 0.6)
                    self.assertEqual(end.convert("RGBa").tobytes(), animator.images["idle", 0].convert("RGBa").tobytes())

    def test_seated_hit_regions_follow_the_head_orange_and_lap_pouch(self):
        pose = ("nest-loop", 0)
        self.assertEqual(hit_zone(96, 163, 192, 208, pose), HitZone.POUCH)
        self.assertEqual(hit_zone(96, 103, 192, 208, pose), HitZone.HEAD)
        self.assertTrue(is_hat(96, 59, 192, 208, pose))
        self.assertTrue(is_hat(96, 30, 192, 208, ("nest-wake", 47)))
    def test_sit_hold_wake_and_idle_have_matching_visible_seams(self):
        library = ClipLibrary(ASSETS / "clips")
        for before, after in (("nest-enter", "nest-settle"), ("nest-settle", "nest-loop"),
                              ("nest-loop", "nest-wake")):
            self.assertEqual(library.frame(before, 100).convert("RGBa").tobytes(),
                             library.frame(after, 0).convert("RGBa").tobytes())

    def test_cancelling_a_seated_rest_does_not_jump_to_standing_sleep(self):
        paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                 if p.is_dir() and any(p.glob("frame_*.png"))}
        animator = SpriteAnimator(paths, 0)
        animator.nest_active = True
        before = animator._dense_frame("sleep", 0.4)
        animator.nest_active = False
        after = animator._dense_frame("wake", 0)
        self.assertEqual(before.convert("RGBa").tobytes(), after.convert("RGBa").tobytes())
        self.assertEqual(animator.wake_family, "nest")
        self.assertEqual(animator._dense_frame("wake", 1.6).convert("RGBa").tobytes(),
                         animator.images["idle", 0].convert("RGBa").tobytes())
