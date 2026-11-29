"""Presentation clock; does not change action or reminder clocks."""

import ctypes
from math import ceil, floor
import sys


FRAME_PERIOD = 1 / 30


def frame_deadline(previous: float, now: float) -> tuple[float, int]:
    next_at = previous + FRAME_PERIOD
    if next_at <= now:
        next_at += (1 + floor((now - next_at) / FRAME_PERIOD)) * FRAME_PERIOD
    return next_at, max(1, ceil((next_at - now) * 1000))


def _load_winmm():
    if sys.platform != "win32" or sys.getwindowsversion().build < 19041:
        return None
    try:
        return ctypes.WinDLL("winmm")
    except OSError:
        return None


class InteractionTimer:
    """Scoped Windows timer request, supported only on per-process versions."""

    def __init__(self):
        self._api = _load_winmm()
        self.active = False

    def set_active(self, wanted: bool) -> None:
        if self._api is None or self.active == wanted:
            return
        if wanted:
            self.active = self._api.timeBeginPeriod(1) == 0
            if not self.active:
                self._api = None
        else:
            self._api.timeEndPeriod(1)
            self.active = False
