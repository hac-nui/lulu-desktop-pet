"""Shared client-image coordinates for feet, rolling props and the nest contact."""

from lulu_pet.movement import Point

FOOT_X = 96
GROUND_Y = 187
ORANGE_RADIUS = 18
PUSH_START = {-1: 32, 1: 160}
ROLL_PUSH_TRAVEL = 15
PASS_PUSH_TRAVEL = 11
CUSHION_SIZE = (160, 24)
CUSHION_CONTACT = (80, 12)


def ground_anchor(origin, scale, client_offset=Point(0, 0)):
    return Point(round(origin.x + client_offset.x + FOOT_X * scale),
                 round(origin.y + client_offset.y + GROUND_Y * scale))


def nest_origin(anchor, scale, area, client_offset=Point(0, 0)):
    point = Point(round(anchor.x - FOOT_X * scale - client_offset.x),
                  round(anchor.y - GROUND_Y * scale - client_offset.y))
    return area.clamp(point, round(192 * scale + max(0, client_offset.x)),
                      round(208 * scale + max(0, client_offset.y)))


def cushion_origin(client_origin, scale):
    anchor = ground_anchor(client_origin, scale)
    return Point(anchor.x - round(CUSHION_CONTACT[0] * scale),
                 anchor.y - round(CUSHION_CONTACT[1] * scale))


def map_anchor(anchor, previous, current):
    if previous == current:
        return anchor
    x = (anchor.x - previous.x) / max(1, previous.width)
    y = (anchor.y - previous.y) / max(1, previous.height)
    return Point(round(current.x + x * current.width), round(current.y + y * current.height))
