"""Play a grounded dance phrase and acknowledge a clap on the next beat."""

from dataclasses import dataclass
from math import floor


FPS = 30
READY_FRAMES = 14
ROUTINE_FRAMES = 107
OUTRO_FRAMES = 30
GENTLE_FRAMES = 30
BEAT_FRAMES = 15
CLAP_BEATS = range(READY_FRAMES, READY_FRAMES + ROUTINE_FRAMES - BEAT_FRAMES + 1, BEAT_FRAMES)
ROUTINE_CLIPS = {"dance-routine", "dance-routine-clap"}
# Weight-bearing contacts in the cross-step, pivot and return to centre.
ROUTINE_LANDINGS = (0, 7, 17, 29, 41, 50, 62, 71, 84, 94, 106)
FRONT_LANDINGS = (7, 22, 92, 106)
SETTLE_CLIP = "dance-settle"
SETTLE_FRAMES = 10
SETTLE_FPS = 45


@dataclass(frozen=True)
class DanceFrame:
    clip: str
    age: float


def release_frame(clip: str, index: int, count: int) -> int:
    if clip in ROUTINE_CLIPS and count == ROUTINE_FRAMES:
        # Reverse the outward turn while the face is still visible. Once
        # the back comes into view, finish the pivot in its original direction.
        if 30 <= index < 38:
            return 22
        if 38 <= index <= 92:
            return 92
        return min(FRONT_LANDINGS, key=lambda landing: abs(index - landing))
    if clip == "dance-ready":
        return 0
    if clip == "dance-outro":
        # The last phrase starts on the floor, springs up, then lands at 17.
        return 0 if index < 2 else 17 if index <= 17 else count - 1
    if clip == "dance-routine-gentle" and index < count / 2:
        return 0
    return count - 1


def settle_slot(clip: str, landing: int) -> int | None:
    if clip in ROUTINE_CLIPS and landing in FRONT_LANDINGS:
        offset = len(FRONT_LANDINGS) if clip == "dance-routine-clap" else 0
        return offset + FRONT_LANDINGS.index(landing)
    if clip == "dance-outro" and landing in (0, 17):
        return 2 * len(FRONT_LANDINGS) + int(landing == 17)
    return None


@dataclass(frozen=True)
class DanceExit:
    clip: str
    first: int
    landing: int
    settle_first: int | None

    @property
    def turn_seconds(self) -> float:
        return min(0.54, abs(self.landing - self.first) / 66)

    @property
    def duration(self) -> float:
        settle_seconds = (SETTLE_FRAMES - 1) / SETTLE_FPS if self.settle_first is not None else 0
        return self.turn_seconds + settle_seconds

    def pose(self, age: float) -> tuple[str, int]:
        # At t=0 preserve the exact frame the user interrupted, including a clap.
        if age <= 1e-7:
            return self.clip, self.first
        turn = self.turn_seconds
        if age < turn or self.settle_first is None:
            progress = min(1.0, age / turn) if turn else 1.0
            index = round(self.first + (self.landing - self.first) * progress)
            return self.source_clip(self.clip, self.first, index), index
        if age >= self.duration - 1e-7:
            return SETTLE_CLIP, self.settle_first + SETTLE_FRAMES - 1
        step = min(SETTLE_FRAMES - 1, int((age - turn) * SETTLE_FPS + 1e-6))
        return SETTLE_CLIP, self.settle_first + step

    @staticmethod
    def source_clip(clip: str, first: int, index: int) -> str:
        # Only the beat selected by the user is a clap. Its first and last
        # poses coincide with the main track, including on a reverse path.
        if clip == "dance-routine-clap" and index // BEAT_FRAMES != first // BEAT_FRAMES:
            return "dance-routine"
        return clip


class DanceSession:
    def __init__(self, now: float, *, reduced_motion: bool = False, hat_interlude: bool = False):
        self.started_at = now
        self.reduced_motion = reduced_motion
        self.hat_interlude = hat_interlude and not reduced_motion
        self.last_clap_at = float("-inf")
        self.cheer_at = None
        self.active = True
        self.finished_at = None

    def clap(self, now: float) -> None:
        if not self.active or self.reduced_motion or now - self.last_clap_at < 1.2:
            return
        at = (now - self.started_at) * FPS
        beat = next((beat for beat in CLAP_BEATS if beat > at + 1e-6), None)
        if beat is not None:
            self.cheer_at = beat
            self.last_clap_at = now

    def advance(self, now: float) -> DanceFrame | None:
        if not self.active:
            return None
        at = max(0, floor((now - self.started_at) * FPS + 1e-6))
        if self.reduced_motion:
            if at < GENTLE_FRAMES:
                return DanceFrame("dance-routine-gentle", at / FPS)
            duration = GENTLE_FRAMES
        else:
            outro_at = READY_FRAMES + ROUTINE_FRAMES
            if at < READY_FRAMES:
                return DanceFrame("dance-ready", at / FPS)
            if at < outro_at:
                if self.cheer_at is not None:
                    if self.cheer_at <= at < self.cheer_at + BEAT_FRAMES:
                        return DanceFrame("dance-routine-clap", (at - READY_FRAMES) / FPS)
                    if at >= self.cheer_at + BEAT_FRAMES:
                        self.cheer_at = None
                return DanceFrame("dance-routine", (at - READY_FRAMES) / FPS)
            duration = outro_at + OUTRO_FRAMES
            if at < duration:
                return DanceFrame("dance-outro", (at - outro_at) / FPS)
            if self.hat_interlude:
                if at < duration + 3 * FPS:
                    return DanceFrame("balance", (at - duration) / FPS)
                duration += 3 * FPS
        self.active = False
        self.finished_at = self.started_at + duration / FPS
        return None

    def shift_clock(self, delta: float) -> None:
        self.started_at += delta
        self.last_clap_at += delta
        if self.finished_at is not None:
            self.finished_at += delta

    def cancel(self, now: float) -> None:
        self.active = False
        self.cheer_at = None
        self.finished_at = now
