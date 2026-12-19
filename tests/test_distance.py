"""Test the top-down distance math on MADE-UP rotated boxes whose answers we know by hand.

    docker compose exec node0 python tests/test_distance.py

Every car is 90 px long x 36 px wide. A car is 4.5 m long -> 1 px = 4.5 / 90 = 0.05 m.
"""
from common.distance import find_unsafe, gap_meters, same_lane


def upright(x, y, w, h):
    """4 corners of a box that is not rotated."""
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


cars = [
    # cars 0, 1, 2 drive left-right in ONE lane, nose to tail
    {"type": "car", "corners": upright(0, 0, 90, 36)},     # 0
    {"type": "car", "corners": upright(100, 0, 90, 36)},   # 1: in front of car 0, gap 10 px = 0.5 m -> UNSAFE
    {"type": "car", "corners": upright(230, 0, 90, 36)},   # 2: in front of car 1, gap 40 px = 2.0 m -> safe
    {"type": "car", "corners": upright(0, 66, 36, 90)},    # 3: standing up-down, 30 px below car 0 = 1.5 m -> safe
    # 4: DIAGONAL car (45 degrees). Its nearest corner (330, 50) is 10 px right and 14 px
    #    below car 2's corner (320, 36): sqrt(10^2 + 14^2) = 17.2 px = 0.86 m -> UNSAFE
    {"type": "car", "corners": [[330, 50], [393.64, 113.64], [368.18, 139.10], [304.54, 75.46]]},
    # 5: NEXT LANE: parallel to car 1, just 12 px (0.6 m) below it, but its centre is
    #    48 px = 2.4 m to the side -> more than half a lane (1.75 m) -> different lane -> OK
    {"type": "car", "corners": upright(100, 48, 90, 36)},
]

for i in range(len(cars)):
    for j in range(i + 1, len(cars)):
        print(f"car {i} <-> car {j}: {gap_meters(cars[i], cars[j]):5.2f} m")

print("\nsame lane as car 0:", [j for j in range(1, len(cars)) if same_lane(cars[0], cars[j])])
print("same lane as car 1:", [j for j in range(len(cars)) if j != 1 and same_lane(cars[1], cars[j])])
unsafe = find_unsafe(cars)
print("\nUNSAFE pairs:", unsafe)

# Only car 0 -> car 1 counts: same lane, nose to tail, 0.5 m.
#   car 2 <-> 4 (0.86 m): the diagonal car points another way -> not its lane
#   car 1 <-> 5 (0.6 m):  side by side in the NEXT lane -> not counted
expected = [{"a": 0, "b": 1, "distance_m": 0.5}]
assert unsafe == expected, f"expected {expected}"
print("OK: matches the hand calculation")
