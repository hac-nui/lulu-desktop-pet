"""Low-frequency companionship and opt-in, non-stacking gesture reminders."""

from dataclasses import dataclass, replace

from lulu_pet.companion import Action


@dataclass(frozen=True)
class WorkBuddy:
    next_action_at: float
    next_break_at: float | None
    break_minutes: int = 0
    cycle: int = 0

    @classmethod
    def new(cls, now: float, break_minutes: int = 0):
        if type(break_minutes) is not int or not 0 <= break_minutes <= 180:
            raise ValueError("Unsupported break interval")
        return cls(now + 65, now + break_minutes * 60 if break_minutes else None, break_minutes)

    def postpone(self, now: float):
        return replace(self, next_action_at=max(self.next_action_at, now + 45))

    def shift_clock(self, delta: float):
        return replace(self, next_action_at=self.next_action_at + delta,
                       next_break_at=None if self.next_break_at is None else self.next_break_at + delta)

    def advance(self, now: float, allowed: bool, interval: float = 75, reminders_allowed: bool = True,
                *, motions_allowed: bool = True):
        if not allowed:
            return self, None
        if reminders_allowed and self.next_break_at is not None and now >= self.next_break_at:
            return replace(self, next_break_at=now + self.break_minutes * 60,
                           next_action_at=now + interval), Action.BREAK_STRETCH
        if not motions_allowed or now < self.next_action_at:
            return self, None
        actions = (Action.WORK_BREATHE, Action.WORK_NAP, Action.WORK_STRETCH)
        return replace(self, cycle=self.cycle + 1, next_action_at=now + interval), actions[self.cycle % len(actions)]
