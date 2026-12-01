"""Time and sprite-space contact shared by the gift atlas and the orange."""

from dataclasses import dataclass

from lulu_pet.movement import Point


GIFT_FPS = 30
GIFT_FRUIT_SIZE = 32
GIFT_WAIT_SECONDS = 6
GIFT_LAST_FRAME = 30
GIFT_WAIT_START = GIFT_LAST_FRAME + 1
GIFT_WAIT_POSES = 24
GIFT_TAKE_JOIN = GIFT_WAIT_START + GIFT_WAIT_POSES
GIFT_JOIN_FRAMES = 3
GIFT_TAKE_START = GIFT_TAKE_JOIN + GIFT_WAIT_POSES * GIFT_JOIN_FRAMES
GIFT_TAKE_FRAMES = 24
GIFT_TIMEOUT_START = GIFT_TAKE_START + GIFT_TAKE_FRAMES
GIFT_TIMEOUT_FRAMES = 29
GIFT_TIMEOUT_SECONDS = 1.15
GIFT_FRAME_COUNT = GIFT_TIMEOUT_START + GIFT_TIMEOUT_FRAMES
# Calibrated to the two photographed palms. The fruit travels with the
# forelimb, starting and ending behind the flank in actor coordinates.
GIFT_CONTACT = {
    1: (
        ((0, (118, 136)), (10, (131, 129)), (12, (144, 112)), (14, (154, 105)),
         (16, (159, 102)), (18, (163, 98)), (22, (167, 100)), (30, (168, 100))),
        ((0, (168, 100)), (23, (168, 100.6))),
        ((0, (168, 100)), (6, (168, 100)), (10, (166, 102)), (12, (164, 105)),
         (14, (161, 111)), (16, (155, 117)), (18, (148, 126)), (20, (121, 134)),
         (28, (118, 136))),
    ),
    -1: (
        ((0, (73, 136)), (10, (60, 130)), (12, (49, 120)), (14, (43, 111)),
         (16, (36, 108)), (19, (31, 103)), (23, (27, 100)), (30, (26, 100))),
        ((0, (26, 100)), (23, (25, 100))),
        ((0, (26, 100)), (6, (26, 100)), (10, (28, 102)), (14, (33, 108)),
         (17, (41, 117)), (20, (60, 129)), (24, (66, 134)), (28, (73, 136))),
    ),
}


@dataclass(frozen=True)
class GiftHit:
    """Client-relative exposed pixels from the same frame as the fruit."""

    bounds: tuple[int, int, int, int]
    pixels: bytes

    def contains(self, x: int, y: int) -> bool:
        left, top, width, height = self.bounds
        x, y = x - left, y - top
        return 0 <= x < width and 0 <= y < height and bool(self.pixels[y * width + x])


def ease(value):
    t = min(1.0, max(0.0, value))
    return t * t * (3 - 2 * t)


def _track(keys, sample):
    for (start, a), (end, b) in zip(keys, keys[1:]):
        if sample <= end:
            t = ease((sample - start) / (end - start))
            return tuple(x + (y - x) * t for x, y in zip(a, b))
    return keys[-1][1]


def gift_wait_pose(age):
    sample = int(max(0, age) * GIFT_FPS + 1e-6)
    # A longer look at the fruit, a shorter second look and a final breath.
    keys = ((0, (0,)), (29, (12,)), (41, (23,)), (55, (15,)), (79, (0,)),
            (96, (5,)), (110, (16,)), (119, (22,)), (129, (11,)), (148, (0,)),
            (165, (7,)), (179, (0,)))
    return round(_track(keys, sample)[0])


def gift_take_frame(wait_pose, elapsed):
    if elapsed == 0:
        return GIFT_WAIT_START + wait_pose
    if elapsed <= GIFT_JOIN_FRAMES:
        return GIFT_TAKE_JOIN + wait_pose * GIFT_JOIN_FRAMES + elapsed - 1
    return min(GIFT_TIMEOUT_START - 1, GIFT_TAKE_START + elapsed - GIFT_JOIN_FRAMES - 1)


def gift_timeout_frame(age):
    return GIFT_TIMEOUT_START + min(GIFT_TIMEOUT_FRAMES - 1,
                                    int(GIFT_TIMEOUT_FRAMES * max(0, age) / GIFT_TIMEOUT_SECONDS + 1e-6))


def gift_cancel_segments(frame):
    """Stay on the current gift branch until the empty paw reaches rest."""
    if frame <= GIFT_LAST_FRAME:
        return [(frame, 0)]
    if frame < GIFT_TAKE_JOIN:
        first = GIFT_TAKE_JOIN + (frame - GIFT_WAIT_START) * GIFT_JOIN_FRAMES
        return [(frame, frame), (first, first + GIFT_JOIN_FRAMES - 1),
                (GIFT_TAKE_START, GIFT_TIMEOUT_START - 1)]
    if frame < GIFT_TAKE_START:
        remaining = GIFT_JOIN_FRAMES - 1 - (frame - GIFT_TAKE_JOIN) % GIFT_JOIN_FRAMES
        return [(frame, frame + remaining), (GIFT_TAKE_START, GIFT_TIMEOUT_START - 1)]
    if frame < GIFT_TIMEOUT_START:
        return [(frame, GIFT_TIMEOUT_START - 1)]
    return [(frame, GIFT_FRAME_COUNT - 1)]


def gift_orange(direction, frame):
    reach, wait, tuck = GIFT_CONTACT[direction]
    if frame <= GIFT_LAST_FRAME:
        return Point(*_track(reach, frame))
    if frame >= GIFT_TIMEOUT_START:
        return Point(*_track(tuck, frame - GIFT_TIMEOUT_START))
    return Point(*_track(wait, frame - GIFT_WAIT_START))


def gift_foreground(fruit, actor_alpha, origin, *, shade_contact=False):
    """Expose the fruit around the paw and shade its lower edge at contact."""
    from PIL import Image, ImageChops, ImageFilter

    left, top = origin
    cover = actor_alpha.crop((left, top, left + fruit.width, top + fruit.height))
    visible = ImageChops.subtract(fruit.getchannel("A"), cover)
    if visible.getbbox() is None:
        return None
    if shade_contact:
        width, height = fruit.size
        gap = max(1, round(height * .06))
        support = actor_alpha.crop((left, top + gap, left + width, top + height + gap))
        if support.getbbox() is None:
            result = fruit.copy()
        else:
            support = support.filter(ImageFilter.GaussianBlur(max(.5, height * .026)))
            # Consider the paw below the lower half of the fruit. Neck and
            # body pixels beside its leaf cannot cast this contact shadow.
            falloff = Image.linear_gradient("L").resize((1, height)).point(
                [round(150 * ease((i / 255 - .54) / .35)) for i in range(256)])
            amount = ImageChops.multiply(support, falloff.resize(fruit.size))
            rgb = fruit.convert("RGB")
            tint = Image.new("RGB", fruit.size, (199, 156, 115))
            result = Image.composite(ImageChops.multiply(rgb, tint), rgb, amount)
    else:
        result = fruit.copy()
    result.putalpha(visible)
    return result
