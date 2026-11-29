import unittest

from lulu_pet.dance import (BEAT_FRAMES, FPS, FRONT_LANDINGS, GENTLE_FRAMES, OUTRO_FRAMES, READY_FRAMES,
                           ROUTINE_FRAMES, DanceSession, release_frame)


class DanceSessionTests(unittest.TestCase):
    def test_authored_frame_clock_continues_from_the_first_step_through_setdown(self):
        dance = DanceSession(100)
        sections = (("dance-ready", READY_FRAMES), ("dance-routine", ROUTINE_FRAMES),
                    ("dance-outro", OUTRO_FRAMES))
        elapsed = 0
        for clip, count in sections:
            for index in range(count):
                frame = dance.advance(100 + elapsed / FPS)
                self.assertEqual(frame.clip, clip)
                self.assertEqual(frame.age, index / FPS)
                elapsed += 1
        self.assertIsNone(dance.advance(100 + elapsed / FPS))
        self.assertEqual(dance.finished_at, 100 + elapsed / FPS)

    def test_claps_acknowledge_the_next_beat_without_restarting_the_footwork(self):
        dance = DanceSession(0)
        beat = READY_FRAMES + 2 * BEAT_FRAMES
        for _ in range(20):
            dance.clap((beat - 3) / FPS)
        self.assertEqual(dance.cheer_at, beat)
        self.assertEqual(dance.advance((beat - 1) / FPS).clip, "dance-routine")
        for index in range(beat, beat + BEAT_FRAMES):
            frame = dance.advance(index / FPS)
            self.assertEqual(frame.clip, "dance-routine-clap")
            self.assertEqual(frame.age, (index - READY_FRAMES) / FPS)
        dance.clap((beat + BEAT_FRAMES) / FPS)
        frame = dance.advance((beat + BEAT_FRAMES) / FPS)
        self.assertEqual(frame.clip, "dance-routine")
        self.assertEqual(frame.age, 3 * BEAT_FRAMES / FPS)
        self.assertIsNone(dance.cheer_at)

    def test_late_claps_allow_the_final_stance_to_finish(self):
        dance = DanceSession(0)
        last=(READY_FRAMES+ROUTINE_FRAMES-1)/FPS
        dance.clap(last)
        self.assertEqual(dance.advance(last).clip, "dance-routine")
        self.assertEqual(dance.advance(last+1/FPS).clip, "dance-outro")
        dance.clap(4.5)
        self.assertEqual(dance.advance(4.77).clip, "dance-outro")
        self.assertIsNone(dance.advance(5.1))

    def test_optional_hat_accent_runs_after_the_authored_setdown(self):
        dance = DanceSession(0, hat_interlude=True)
        self.assertEqual(dance.advance(4.9).clip, "dance-outro")
        self.assertEqual(dance.advance(5.1).clip, "balance")
        self.assertIsNone(dance.advance(8.1))

    def test_reduced_motion_uses_one_gentle_nod_and_coalesces_clap(self):
        dance = DanceSession(0, reduced_motion=True, hat_interlude=True)
        dance.clap(0.2)
        self.assertEqual(dance.advance(.4).clip, "dance-routine-gentle")
        self.assertIsNone(dance.cheer_at)
        self.assertIsNone(dance.advance(GENTLE_FRAMES / FPS))

    def test_pause_keeps_the_exact_authored_frame_and_clap_clock(self):
        dance = DanceSession(10)
        dance.clap(10.4)
        before = dance.advance(10.6)
        dance.shift_clock(100)
        self.assertEqual(before, dance.advance(110.6))
        self.assertEqual(dance.last_clap_at, 110.4)

    def test_cancel_stops_immediately_and_no_late_clap_revives_it(self):
        dance = DanceSession(0)
        dance.advance(2)
        dance.cancel(2)
        dance.clap(3)
        self.assertIsNone(dance.advance(3))
        self.assertIsNone(dance.cheer_at)

    def test_takeover_completes_a_front_facing_landing(self):
        for clip in ("dance-routine", "dance-routine-clap"):
            for frame in range(ROUTINE_FRAMES):
                landing = release_frame(clip, frame, ROUTINE_FRAMES)
                self.assertIn(landing, FRONT_LANDINGS)
                if 30 <= frame < 38:
                    self.assertEqual(landing, 22)
                elif 38 <= frame <= 92:
                    self.assertEqual(landing, 92)
                else:
                    self.assertLessEqual(abs(landing - frame), 8)
