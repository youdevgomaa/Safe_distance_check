import math

import numpy as np
from shapely.geometry import Polygon

SAFE_DISTANCE_M = 1.0
SAME_DIRECTION_DEG = 20
HALF_LANE_M = 1.75
REAL_LENGTH_M = {"car": 4.5, "motorcycle": 2.0, "bus": 12.0, "truck": 8.0}


def length_px(car):
    """Long side of the rotated box = the vehicle's length in pixels."""
    (ax, ay), (bx, by), (cx, cy) = car["corners"][:3]
    return max(math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by), 1)


def meters_per_pixel(car):
    """How many meters one pixel is worth, near this car."""
    return REAL_LENGTH_M[car["type"]] / length_px(car)


def heading(car):
    """Direction the car points, as a unit vector along its LONG side (front/back unknown)."""
    (ax, ay), (bx, by), (cx, cy) = car["corners"][:3]
    side1, side2 = np.array([bx - ax, by - ay]), np.array([cx - bx, cy - by])
    long_side = side1 if np.hypot(*side1) >= np.hypot(*side2) else side2
    return long_side / max(np.hypot(*long_side), 1e-9)


def center(car):
    return np.mean(np.array(car["corners"], float), axis=0)


def same_lane(a, b):
    """True if b is in front of / behind a in the SAME lane (not beside it in another lane).
    1. same direction: the long sides are (almost) parallel
    2. same line: measured across that direction, the centres are less than half a lane apart
    """
    ha, hb = heading(a), heading(b)
    cos_angle = abs(float(ha @ hb))
    if cos_angle < math.cos(math.radians(SAME_DIRECTION_DEG)):
        return False
    direction = ha if float(ha @ hb) >= 0 else -ha
    direction = (direction + hb) / np.hypot(*(direction + hb))
    across = np.array([-direction[1], direction[0]])
    sideways_px = abs(float((center(b) - center(a)) @ across))
    scale = (meters_per_pixel(a) + meters_per_pixel(b)) / 2
    return sideways_px * scale < HALF_LANE_M


def gap_meters(a, b):
    """Shortest distance between the two car bodies, in meters (0 if the shapes touch)."""
    pixels = Polygon(a["corners"]).distance(Polygon(b["corners"]))
    scale = (meters_per_pixel(a) + meters_per_pixel(b)) / 2
    return pixels * scale


def nearest_gaps(cars):
    """For each car: the closest car in ITS lane and the gap to it (None if its lane is empty)."""
    nearest = []
    for i, a in enumerate(cars):
        others = [
            (gap_meters(a, b), j)
            for j, b in enumerate(cars)
            if j != i and same_lane(a, b)
        ]
        if not others:
            nearest.append(None)
            continue
        d, j = min(others)
        nearest.append({"car": j, "distance_m": round(d, 2)})
    return nearest


def find_unsafe(cars):
    """Check every pair of cars in the same lane. Returns the pairs closer than SAFE_DISTANCE_M."""
    unsafe = []
    for i in range(len(cars)):
        for j in range(i + 1, len(cars)):
            if not same_lane(cars[i], cars[j]):
                continue
            d = gap_meters(cars[i], cars[j])
            if d < SAFE_DISTANCE_M:
                unsafe.append({"a": i, "b": j, "distance_m": round(d, 2)})
    return unsafe
