"""Autonomous timing only. Manual actions and authored animation clocks are unchanged."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Frequency:
    habit: float
    story: float
    work: float
    invitations: bool


FREQUENCIES = {
    "quiet": Frequency(120, 360, 180, False),
    "occasional": Frequency(45, 180, 90, True),
    "lively": Frequency(20, 100, 75, True),
}
LABELS = {"quiet": "安静", "occasional": "偶尔", "lively": "活泼"}
