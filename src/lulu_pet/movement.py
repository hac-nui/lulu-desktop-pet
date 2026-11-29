from __future__ import annotations

from dataclasses import dataclass
from math import hypot, sqrt


WALK_SPEED = 190.0


@dataclass(frozen=True)
class Point:
    x: int
    y: int


def distance(a: Point, b: Point) -> float:
    return hypot(b.x - a.x, b.y - a.y)


def is_near(a: Point, b: Point, radius: int) -> bool:
    return distance(a, b) <= radius


def step_toward(current: Point, target: Point, max_step: int) -> Point:
    total = distance(current, target)
    if total == 0 or total <= max_step:
        return target

    ratio = max_step / total
    next_x = round(current.x + (target.x - current.x) * ratio)
    next_y = round(current.y + (target.y - current.y) * ratio)
    return Point(next_x, next_y)


@dataclass(frozen=True)
class Motion:
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0


def ease_toward(state: Motion, target: Point, dt: float, scale: float = 1.0,
                *, speed_limit: float | None = None) -> Motion:
    """Accelerate gently, brake near the target, and keep subpixel progress."""
    if dt <= 0:
        return state
    dt = min(dt, 0.1)
    dx, dy = target.x - state.x, target.y - state.y
    remaining = hypot(dx, dy)
    if remaining < 0.8:
        return Motion(float(target.x), float(target.y))
    walk_speed = WALK_SPEED * scale
    speed_limit = walk_speed if speed_limit is None else speed_limit
    pace_scale = speed_limit / WALK_SPEED
    speed = min(speed_limit, sqrt(2.0*400.0*pace_scale*remaining))
    desired_vx, desired_vy = dx / remaining * speed, dy / remaining * speed
    dvx, dvy = desired_vx - state.vx, desired_vy - state.vy
    change = hypot(dvx, dvy)
    weight = min(1.0, 550.0*pace_scale*dt/change) if change else 1.0
    vx, vy = state.vx + dvx * weight, state.vy + dvy * weight
    if (vx * dx + vy * dy) * dt >= remaining * remaining:
        return Motion(float(target.x), float(target.y))
    return Motion(state.x + vx * dt, state.y + vy * dt, vx, vy)


def beside_cursor(cursor: Point, width: int, height: int, screen_width: int, screen_height: int) -> Point:
    x = cursor.x - width - 14 if cursor.x >= width + 20 else cursor.x + 14
    return Point(max(0, min(x, screen_width - width)),
                 max(0, min(cursor.y - height // 2, screen_height - height)))
