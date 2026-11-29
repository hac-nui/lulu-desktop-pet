"""Read only small, local phase markers published by an explicitly connected workflow."""

from dataclasses import dataclass
from pathlib import Path
import re
import time


MARKER = re.compile(r"(\d{13})-([0-9a-f]{32})-(\d{8})-(thinking|talking|done|failed)\.evt")
TERMINAL = {"done", "failed"}


@dataclass
class Feedback:
    phase: str
    received: float
    expires: float
    reply_until: float


class TaskFeedback:
    def __init__(self, profile: Path, *, started_ms=None):
        self.inbox = profile / "task-events"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.started_ms = int(time.time() * 1000) if started_ms is None else started_ms
        self.next_poll = 0.0
        self.sessions: dict[str, Feedback] = {}

    def poll(self, now: float, *, wall_ms=None) -> None:
        if now < self.next_poll:
            return
        self.next_poll = now + 0.35
        millis = int(time.time() * 1000) if wall_ms is None else wall_ms
        try:
            entries = sorted(self.inbox.glob("*.evt"))
        except OSError:
            return
        for file in entries:
            match = MARKER.fullmatch(file.name)
            if not match:
                continue
            try:
                file.unlink()
            except OSError:
                continue
            stamp, session, _, phase = match.groups()
            if not self.started_ms <= int(stamp) <= millis + 2000 or millis - int(stamp) > 30000:
                continue
            prior = self.sessions.get(session)
            reply_until = 0.0
            if phase == "talking":
                reply_until = now + 0.9
            elif phase == "done" and prior is not None:
                reply_until = prior.reply_until
            expires = now + (3.0 if phase in TERMINAL else 900.0)
            self.sessions[session] = Feedback(phase, now, expires, reply_until)
        self.sessions = {k: v for k, v in self.sessions.items() if v.expires > now}

    def pose(self, now: float) -> tuple[str, int] | None:
        if not self.sessions:
            return None
        current = max(self.sessions.values(), key=lambda v: (v.received, v.expires))
        if now >= current.expires:
            return None
        phase = "talking" if now < current.reply_until else current.phase
        clip = "happy" if phase == "done" else phase
        frames = {"happy": 4, "thinking": 6, "talking": 6, "failed": 8}
        return clip, int(max(0.0, now - current.received) / 0.16) % frames[clip]
