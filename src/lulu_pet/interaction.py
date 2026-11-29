from __future__ import annotations

from enum import Enum
from typing import NamedTuple


class GaitTargets(NamedTuple):
    hat_x: int
    hat_y: int
    nose_x: int
    nose_y: int
    head_x: int
    head_y: int
    pouch_x: int
    pouch_y: int


class HitZone(str, Enum):
    HEAD = "head"
    BODY = "body"
    POUCH = "pouch"


def _seated_progress(pose: tuple | None) -> float:
    if not isinstance(pose, (tuple, list)) or len(pose) != 2 or type(pose[1]) is not int:
        return 0.0
    name, frame = pose
    if name == "sleep-enter":
        return max(0.0,min(1.0,(frame-25)/15))
    if name == "sleep-loop":
        return 1.0
    if name == "wake":
        return max(0.0,min(1.0,(31-frame)/19))
    if name == "nest-enter":
        return max(0.0, min(1.0, (frame - 12) / 10))
    if name in {"nest-loop", "nest-settle", "nest-doze"}:
        return 1.0
    if name == "nest-wake":
        return max(0.0, min(1.0, (27 - frame) / 18))
    return 0.0


def is_hat(x: float, y: float, width: float, height: float, pose: tuple | None = None) -> bool:
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    if isinstance(pose,GaitTargets):
        return ((192*x/width-pose.hat_x)/18)**2 + ((208*y/height-pose.hat_y)/14)**2 <= 1
    center_y = 0.15 + 28 / 208 * _seated_progress(pose)
    return ((x / width - 0.5) / 0.11) ** 2 + ((y / height - center_y) / 0.08) ** 2 <= 1


def is_nose(x: float, y: float, width: float, height: float, pose: tuple | None = None) -> bool:
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    px, py = x / width * 192, y / height * 208
    if isinstance(pose,GaitTargets):
        return ((px-pose.nose_x)/13)**2+((py-pose.nose_y)/9)**2 <= 1
    center_y = 91 + 35 * _seated_progress(pose)
    return ((px - 96) / 13) ** 2 + ((py - center_y) / 9) ** 2 <= 1


def ear_side(x: float, y: float, width: float, height: float, pose: tuple | None = None) -> int:
    """Return the side of a standing ear; the caller checks the painted alpha."""
    if isinstance(pose, GaitTargets) or _seated_progress(pose) > 0:
        return 0
    px, py = x * 192 / width, y * 208 / height
    for side, center in ((-1, 59), (1, 134)):
        if ((px - center) / 11) ** 2 + ((py - 47) / 11) ** 2 <= 1:
            return side
    return 0


def hit_zone(x: int, y: int, width: int, height: int, pose: tuple | None = None) -> HitZone:
    """Classify a click using normalized coordinates so it scales with the window."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")

    normalized_x = x / width
    normalized_y = y / height
    if isinstance(pose,GaitTargets):
        px,py=normalized_x*192,normalized_y*208
        if pose.pouch_x>=0 and ((px-pose.pouch_x)/19)**2+((py-pose.pouch_y)/15)**2<=1:
            return HitZone.POUCH
        if is_hat(x,y,width,height,pose) or is_nose(x,y,width,height,pose):
            return HitZone.HEAD
        return HitZone.HEAD if ((px-pose.head_x)/55)**2+((py-pose.head_y)/45)**2<=1 else HitZone.BODY
    seated = _seated_progress(pose)
    if seated > 0:
        px, py = normalized_x * 192, normalized_y * 208
        if ((px - 60 - 31 * seated) / 22) ** 2 + ((py - 145 - 18 * seated) / 17) ** 2 <= 1:
            return HitZone.POUCH
        if ((px - 96) / 62) ** 2 + ((py - 66 - 35 * seated) / 56) ** 2 <= 1:
            return HitZone.HEAD
        return HitZone.BODY

    if ((normalized_x - 0.5) / 0.32) ** 2 + ((normalized_y - 0.32) / 0.27) ** 2 <= 1:
        return HitZone.HEAD
    if 0.19 <= normalized_x <= 0.48 and 0.58 <= normalized_y <= 0.83:
        return HitZone.POUCH
    return HitZone.BODY
