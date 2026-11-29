"""Local reminder timing, independent of animation, Tk, and application monitoring."""

from dataclasses import dataclass, fields, replace
from datetime import date, datetime, time, timedelta
from math import isfinite


INTERVAL_KINDS = ("water", "toilet", "rest", "look_far", "move")
CALENDAR_KINDS = ("meal", "work_end")
KINDS = INTERVAL_KINDS + CALENDAR_KINDS
SNOOZE_SECONDS = {"later": 600, "later5": 300, "later15": 900}
CALENDAR_WAITING = {"deferred", "game"}


@dataclass(frozen=True)
class ReminderOptions:
    water_enabled: bool = True
    water_minutes: int = 60
    toilet_enabled: bool = True
    toilet_minutes: int = 90
    schedule_enabled: bool = False
    start_minute: int = 540
    end_minute: int = 1080
    weekdays_only: bool = False
    private_toilet: bool = False
    standard_window: bool = False
    display_size: str = "prominent"
    display_position: str = "top_center"
    look_far_enabled: bool = False
    look_far_minutes: int = 30
    move_enabled: bool = False
    move_minutes: int = 60
    meal_enabled: bool = False
    meal_minute: int = 720
    meal_days: tuple[int, ...] = tuple(range(7))
    work_end_enabled: bool = False
    work_end_minute: int = 1080
    work_end_days: tuple[int, ...] = (0, 1, 2, 3, 4)

    def __post_init__(self):
        for name in ("water_enabled", "toilet_enabled", "schedule_enabled", "weekdays_only", "private_toilet",
                     "standard_window", "look_far_enabled", "move_enabled", "meal_enabled", "work_end_enabled"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be a boolean")
        for name in ("water_minutes", "toilet_minutes", "look_far_minutes", "move_minutes"):
            if type(getattr(self, name)) is not int or not 1 <= getattr(self, name) <= 240:
                raise ValueError(f"{name} must be 1 to 240 minutes")
        for name in ("start_minute", "end_minute", "meal_minute", "work_end_minute"):
            if type(getattr(self, name)) is not int or not 0 <= getattr(self, name) < 1440:
                raise ValueError(f"{name} must be a minute of the day")
        if self.display_size not in ("compact", "prominent", "large"):
            raise ValueError("Unknown reminder display size")
        if self.display_position not in ("top_center", "top_right", "pet", "center"):
            raise ValueError("Unknown reminder display position")
        for kind in CALENDAR_KINDS:
            days = getattr(self, kind + "_days")
            if (not isinstance(days, (tuple, list))
                    or any(type(day) is not int or not 0 <= day <= 6 for day in days)
                    or len(set(days)) != len(days)
                    or (not days and getattr(self, kind + "_enabled"))):
                raise ValueError(f"Invalid reminder weekdays: {kind}")
            object.__setattr__(self, kind + "_days", tuple(sorted(days)))

    @classmethod
    def from_dict(cls, data):
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise ValueError("Reminder options must be an object")
        return cls(**{field.name: data[field.name] for field in fields(cls) if field.name in data})

    def is_active(self, local: datetime):
        minute = local.hour * 60 + local.minute
        day = local.weekday()
        if self.schedule_enabled:
            if self.start_minute < self.end_minute:
                inside = self.start_minute <= minute < self.end_minute
            elif self.start_minute > self.end_minute:
                inside = minute >= self.start_minute or minute < self.end_minute
                if minute < self.end_minute:
                    day = (day - 1) % 7
            else:
                inside = True
            if not inside:
                return False
        return not self.weekdays_only or day < 5


@dataclass(frozen=True)
class CalendarReminderState:
    day: str
    state: str
    snoozed: bool = False
    deadline: float | None = None

    def __post_init__(self):
        if type(self.day) is not str or date.fromisoformat(self.day).isoformat() != self.day:
            raise ValueError("Invalid calendar reminder day")
        if (not isinstance(self.state, str)
                or self.state not in CALENDAR_WAITING | {"offered", "shown", "done", "skipped", "snoozed"}
                or type(self.snoozed) is not bool):
            raise ValueError("Invalid calendar reminder state")
        if self.state in CALENDAR_WAITING | {"snoozed"} or self.state == "offered" and self.deadline is not None:
            if type(self.deadline) not in (int, float) or not isfinite(self.deadline) or not 0 <= self.deadline < 1e12:
                raise ValueError("Invalid calendar reminder deadline")
        elif self.deadline is not None:
            raise ValueError("Unexpected calendar reminder deadline")


@dataclass(frozen=True)
class ReminderSnapshot:
    water_due: float | None = None
    toilet_due: float | None = None
    rest_due: float | None = None
    saved_at: float | None = None
    mute_until: float | None = None
    look_far_due: float | None = None
    move_due: float | None = None
    meal_calendar: CalendarReminderState | None = None
    work_end_calendar: CalendarReminderState | None = None

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name.endswith("_calendar"):
                if isinstance(value, dict):
                    try:
                        value = CalendarReminderState(**value)
                    except TypeError as error:
                        raise ValueError("Invalid calendar reminder snapshot") from error
                    object.__setattr__(self, field.name, value)
                if value is not None and not isinstance(value, CalendarReminderState):
                    raise ValueError("Invalid calendar reminder snapshot")
                continue
            if value is not None and (type(value) not in (float, int) or not isfinite(value) or not 0 <= value < 1e12):
                raise ValueError(f"Invalid reminder timestamp: {field.name}")

    @classmethod
    def from_dict(cls, data):
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise ValueError("Reminder state must be an object")
        return cls(**{field.name: data[field.name] for field in fields(cls) if field.name in data})


class ReminderScheduler:
    display_seconds = 15
    preparation_limit = 8
    notice_cooldown = 120
    recovery_seconds = 30
    sleep_gap = 60
    snooze_seconds = 600
    max_snooze_seconds = 900
    presentation_grace_seconds = 600

    def __init__(self, now, wall, options, snapshot=None, *, rest_minutes=0, rest_enabled=False):
        if not isinstance(options, ReminderOptions) or snapshot is not None and not isinstance(snapshot, ReminderSnapshot):
            raise ValueError("Invalid reminder configuration or state")
        self.options = options
        self.rest_minutes = 0
        self.rest_enabled = False
        self._due = {}
        self.pending = ()
        self.offer_token = 0
        self.expires_at = None
        self.presented_at = None
        self._paused_at = None
        self._inside = True
        self._next_offer_at = now + self.recovery_seconds
        self.last_tick, self.last_wall = now, wall
        self.last_local = None
        self.muted_until = None
        self._was_muted = False
        self.revision = 0
        self._calendar = {}
        self.configure(options, now, rest_minutes=rest_minutes, rest_enabled=rest_enabled)
        snapshot = snapshot or ReminderSnapshot()
        self._calendar = {kind: getattr(snapshot, kind + "_calendar") for kind in CALENDAR_KINDS}
        if snapshot.saved_at is not None and wall >= snapshot.saved_at:
            away = wall - snapshot.saved_at
            # A long absence freezes remaining time, rather than producing missed events.
            base = snapshot.saved_at if away >= self.sleep_gap else wall
            for kind, period in self.periods().items():
                saved = getattr(snapshot, kind + "_due")
                if period is not None and saved is not None:
                    limit = max(period, self.max_snooze_seconds)
                    self._due[kind] = now + min(limit, max(self.recovery_seconds, saved - base))
        self.muted_until = snapshot.mute_until
        if self.muted_until is not None:
            if snapshot.saved_at is not None and wall < snapshot.saved_at:
                self.muted_until = wall + min(86400, max(0, self.muted_until-snapshot.saved_at))
            else:
                self.muted_until = min(self.muted_until, wall+86400)
        self._was_muted = bool(snapshot.mute_until)

    def periods(self):
        periods = {
            kind: getattr(self.options, kind + "_minutes")*60 if getattr(self.options, kind + "_enabled") else None
            for kind in INTERVAL_KINDS if kind != "rest"
        }
        periods["rest"] = self.rest_minutes*60 if self.rest_enabled and self.rest_minutes else None
        return periods

    def configure(self, options, now, *, rest_minutes=None, rest_enabled=None):
        if not isinstance(options, ReminderOptions):
            raise ValueError("Invalid reminder options")
        if rest_minutes is not None and (type(rest_minutes) is not int or not 0 <= rest_minutes <= 180):
            raise ValueError("Rest interval must be 0 to 180 minutes")
        if rest_enabled is not None and type(rest_enabled) is not bool:
            raise ValueError("Rest enabled must be a boolean")
        old = self.periods()
        old_options = self.options
        if (options == self.options and (rest_minutes is None or rest_minutes == self.rest_minutes)
                and (rest_enabled is None or rest_enabled == self.rest_enabled)
                and all(kind in self._due for kind, period in old.items() if period is not None)):
            return
        self.options = options
        if rest_minutes is not None:
            self.rest_minutes = rest_minutes
        if rest_enabled is not None:
            self.rest_enabled = rest_enabled
        base = self._paused_at if self._paused_at is not None else now
        for kind, period in self.periods().items():
            if period is None:
                self._due.pop(kind, None)
            elif old[kind] != period or kind not in self._due:
                self._due[kind] = base + period
        for kind in CALENDAR_KINDS:
            state = self._calendar.get(kind)
            changed = any(getattr(old_options, kind + suffix) != getattr(options, kind + suffix)
                          for suffix in ("_enabled", "_minute", "_days"))
            if changed and state and state.state in CALENDAR_WAITING | {"offered", "shown", "snoozed"}:
                self._set_calendar(kind, state.day, "skipped", state.snoozed)
                self.pending = tuple(item for item in self.pending if item != kind)
        self.pending = tuple(kind for kind in self.pending if kind in self._due or kind in CALENDAR_KINDS)
        self.revision += 1

    def next_due(self, kind):
        return self._due.get(kind)

    @property
    def paused(self):
        return self._paused_at is not None

    def align_rest_deadline(self, deadline):
        if "rest" in self._due and deadline is not None and isfinite(deadline):
            self._due["rest"] = deadline
            self.revision += 1

    def remaining(self, kind, now):
        due = self.next_due(kind)
        base = self._paused_at if self._paused_at is not None else now
        return None if due is None else max(0, due-base)

    def _shift(self, delta):
        self._due = {kind: due+delta for kind, due in self._due.items()}
        self._next_offer_at += delta
        self.revision += 1

    def _reset_cycles(self, now):
        self._due = {kind: now+period for kind, period in self.periods().items() if period is not None}
        self.revision += 1

    def interrupt(self, *, defer_calendar=True):
        if self.pending:
            for kind in self.pending:
                state = self._calendar.get(kind)
                if (defer_calendar and state and state.state == "offered" and state.deadline is not None
                        and self.last_wall <= state.deadline):
                    self._set_calendar(kind, state.day, "deferred", state.snoozed, state.deadline)
                else:
                    self._skip_unshown(kind)
            self.revision += 1
        self.pending = ()
        self.expires_at = self.presented_at = None

    def _set_calendar(self, kind, day, state, snoozed=False, deadline=None):
        self._calendar[kind] = CalendarReminderState(day, state, snoozed, deadline)
        self.revision += 1

    def _skip_unshown(self, kind):
        state = self._calendar.get(kind)
        if state and state.state == "offered":
            self._set_calendar(kind, state.day, "skipped", state.snoozed)

    def _calendar_due(self, kind, wall, local, *, unavailable, muted_until, blocked, game_active, gap):
        day = local.date().isoformat()
        state = self._calendar.get(kind)
        if state and state.day > day:
            return False
        if state and state.day < day and state.state in CALENDAR_WAITING | {"snoozed"}:
            self._set_calendar(kind, state.day, "skipped", state.snoozed)
        second = local.hour*3600 + local.minute*60 + local.second + local.microsecond/1e6
        if not getattr(self.options, kind + "_enabled") or local.weekday() not in getattr(self.options, kind + "_days"):
            return False
        startup = self.last_local is None
        snoozed = bool(state and state.day == day and state.snoozed)
        if state and state.day == day:
            if state.state not in CALENDAR_WAITING | {"snoozed"}:
                if startup and state.state == "offered":
                    self._skip_unshown(kind)
                return False
            if state.state in CALENDAR_WAITING:
                if startup or gap or unavailable or wall > state.deadline:
                    self._set_calendar(kind, day, "skipped", snoozed)
                elif not blocked:
                    self._set_calendar(kind, day, "offered", snoozed, state.deadline)
                    return True
                return False
            scheduled_wall = state.deadline
            if wall < scheduled_wall:
                return False
            late = startup
        else:
            target = getattr(self.options, kind + "_minute") * 60
            if second < target:
                return False
            scheduled_wall = wall-(second-target)
            late = second >= target+60 or (startup and second >= target+1)
        deadline = scheduled_wall+self.presentation_grace_seconds
        if unavailable or gap or late or (muted_until is not None and scheduled_wall < muted_until):
            self._set_calendar(kind, day, "skipped", snoozed)
        elif blocked:
            self._set_calendar(kind, day, "game" if game_active else "deferred", snoozed, deadline)
        else:
            self._set_calendar(kind, day, "offered", snoozed, deadline)
            return True
        return False

    def advance(self, now, wall, local, *, blocked=False, paused=False, game_active=False):
        blocked = blocked or game_active
        delta, wall_delta = max(0, now-self.last_tick), wall-self.last_wall
        self.last_tick, self.last_wall = now, wall
        drift = wall_delta - delta
        if self.muted_until is not None and abs(drift) > self.sleep_gap:
            self.muted_until += drift
            self.revision += 1
        if max(delta, wall_delta) > self.sleep_gap:
            if self._paused_at is None:
                self._shift(delta)
            self.interrupt(defer_calendar=False)
            self._next_offer_at = max(self._next_offer_at, now+self.recovery_seconds)
        muted_until = self.muted_until
        if self._was_muted and (self.muted_until is None or wall >= self.muted_until):
            self._was_muted = False
            self.muted_until = None
            self._reset_cycles(self._paused_at if self._paused_at is not None else now)
        muted = self.muted_until is not None and wall < self.muted_until
        day = local.date().isoformat()
        for kind in self.pending:
            state = self._calendar.get(kind)
            if (state and (state.day != day or state.state == "offered"
                           and state.deadline is not None and wall > state.deadline)):
                self._skip_unshown(kind)
                self.pending = tuple(item for item in self.pending if item != kind)
        calendar = tuple(kind for kind in CALENDAR_KINDS if self._calendar_due(
            kind, wall, local, unavailable=paused or muted or self.paused,
            muted_until=muted_until, blocked=blocked, game_active=game_active,
            gap=max(delta, wall_delta) > self.sleep_gap or abs(drift) > 5,
        ))
        self.last_local = local
        inside = self.options.is_active(local)
        if not inside:
            self._inside = False
        if paused:
            if self._paused_at is None:
                self._paused_at = now
                self.interrupt(defer_calendar=False)
            return None
        if self._paused_at is not None:
            self._shift(max(0, now-self._paused_at))
            self._paused_at = None
            self._next_offer_at = max(self._next_offer_at, now+self.recovery_seconds)
        if muted:
            self._was_muted = True
            self.interrupt(defer_calendar=False)
            return None
        if not inside:
            self.pending = tuple(kind for kind in self.pending if kind in CALENDAR_KINDS)
        elif not self._inside:
            self._inside = True
            self._reset_cycles(now)
        if blocked:
            self.interrupt()
            if not game_active:
                self._next_offer_at = max(self._next_offer_at, now+2)
            return None
        if self.pending:
            if now >= self.expires_at:
                self.interrupt(defer_calendar=False)
            else:
                self.pending += calendar
                return None
        interval = ()
        if inside and (calendar or now >= self._next_offer_at):
            interval = tuple(kind for kind in INTERVAL_KINDS if kind in self._due and now >= self._due[kind])
        due = interval + calendar
        if not due:
            return None
        periods = self.periods()
        for kind in interval:
            self._due[kind] = now + periods[kind]
        self.pending = due
        self.offer_token += 1
        self.expires_at = now + self.preparation_limit + self.display_seconds
        self.presented_at = None
        self._next_offer_at = now + self.notice_cooldown
        self.revision += 1
        return due

    def presented(self, now):
        if self.pending and now >= self.expires_at:
            self.interrupt(defer_calendar=False)
            return False
        if self.pending:
            if self.presented_at is None:
                self.presented_at = now
                self.expires_at = now + self.display_seconds
            for kind in self.pending:
                state = self._calendar.get(kind)
                if state and state.state == "offered":
                    self._set_calendar(kind, state.day, "shown", state.snoozed)
        return bool(self.pending)

    def mark_done(self, kind, now):
        period = self.periods().get(kind)
        if period is None:
            return False
        base = self._paused_at if self._paused_at is not None else now
        self._due[kind] = base + period
        self.pending = tuple(item for item in self.pending if item != kind)
        self.revision += 1
        return True

    def respond(self, kind, response, now, token=None):
        if response not in {"done", "later", "later5", "later15", "skip"}:
            raise ValueError("Unknown reminder response")
        if token is not None and token != self.offer_token:
            return False
        if kind not in self.pending or now >= self.expires_at:
            return False
        if kind in CALENDAR_KINDS:
            state = self._calendar[kind]
            if response in SNOOZE_SECONDS:
                if state.snoozed:
                    return False
                seconds = SNOOZE_SECONDS[response]
                local = self.last_local
                used = local.hour*3600 + local.minute*60 + local.second
                elapsed = max(0, now-self.last_tick)
                if used + elapsed + seconds < 86400:
                    self._set_calendar(kind, state.day, "snoozed", True, self.last_wall+elapsed+seconds)
                else:
                    self._set_calendar(kind, state.day, "skipped")
            else:
                self._set_calendar(kind, state.day, "done" if response == "done" else "skipped", state.snoozed)
            self.pending = tuple(item for item in self.pending if item != kind)
            return True
        self.mark_done(kind, now)
        if response in SNOOZE_SECONDS:
            self._due[kind] = now + SNOOZE_SECONDS[response]
        return True

    def snooze_available(self, kind):
        state = self._calendar.get(kind)
        return not state or not state.snoozed

    def calendar_remaining(self, kind, local):
        if not getattr(self.options, kind + "_enabled"):
            return "关闭"
        state = self._calendar.get(kind)
        if state and state.day == local.date().isoformat():
            if state.state == "snoozed":
                return "已延后"
            if state.state == "game":
                return "游戏结束后提醒"
            if state.state == "deferred":
                return "当前操作结束后提醒"
            if state.state in {"done", "shown", "skipped"}:
                return "今天已处理"
        minute = getattr(self.options, kind + "_minute")
        return f"{minute//60:02d}:{minute%60:02d}" if local.weekday() in getattr(self.options, kind + "_days") else "今天不提醒"

    def mute_until(self, until):
        if until is not None and (type(until) not in (int, float) or not isfinite(until) or not 0 <= until < 1e12):
            raise ValueError("Invalid mute deadline")
        if until == self.muted_until:
            return
        self.muted_until = until
        self._was_muted = True
        self.interrupt(defer_calendar=False)
        self.revision += 1

    def mute_today(self, wall, local):
        midnight = datetime.combine(local.date()+timedelta(days=1), time.min, tzinfo=local.tzinfo)
        end = wall + (midnight-local).total_seconds()
        self.mute_until(end)
        return end

    def snapshot(self, now, wall):
        base = self._paused_at if self._paused_at is not None else now
        # Outside-hours deadlines must not survive a restart into the next active period.
        due = {kind+"_due": wall+max(0, deadline-base) for kind, deadline in self._due.items()} if self._inside else {}
        calendar = {kind+"_calendar": state for kind, state in self._calendar.items()}
        return ReminderSnapshot(**due, **calendar, saved_at=wall, mute_until=self.muted_until)
