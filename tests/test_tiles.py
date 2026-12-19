"""Test strip splitting + merging on MADE-UP pieces whose answer we know.

    docker compose exec node0 python tests/test_tiles.py

Photo 900 px wide, 3 machines -> own strips 0-300, 300-600, 600-900,
halo 90 px -> each machine really gets: 0-390, 210-690, 510-900.
"""
from common.tiles import merge_pieces, split_columns

strips = split_columns(900, 3)
print("strips sent to the machines:", strips)
assert strips == [(0, 390), (210, 690), (510, 900)]

pieces = [
    # car A sits on the cut at x=300: strip 0 sees it cut off at 390, strip 1 sees all of it
    {"type": "car", "box": [250, 400, 390, 500], "confidence": 0.7, "strip": 0, "cut_right": True},
    {"type": "car", "box": [250, 402, 420, 498], "confidence": 0.9, "strip": 1},
    # car B only in strip 1, car C only in strip 2, side by side (no overlap) -> stay 2 cars
    {"type": "car", "box": [400, 300, 500, 360], "confidence": 0.8, "strip": 1},
    {"type": "car", "box": [520, 300, 600, 360], "confidence": 0.8, "strip": 2},
    # car D in the halo: both strip 1 and strip 2 see it fully -> 1 car, not 2
    {"type": "car", "box": [560, 500, 640, 560], "confidence": 0.6, "strip": 1},
    {"type": "car", "box": [561, 501, 641, 559], "confidence": 0.8, "strip": 2},
    # cars E and F: two WHOLE cars (not cut), F partly behind E -> they overlap, but stay 2 cars
    {"type": "car", "box": [600, 200, 680, 280], "confidence": 0.8, "strip": 1},
    {"type": "car", "box": [620, 190, 720, 290], "confidence": 0.8, "strip": 2},
    # a long bus across ALL three strips: three pieces -> 1 bus
    {"type": "bus", "box": [10, 100, 390, 250], "confidence": 0.5, "strip": 0, "cut_right": True},
    {"type": "bus", "box": [210, 105, 690, 248], "confidence": 0.6, "strip": 1, "cut_left": True, "cut_right": True},
    {"type": "bus", "box": [510, 100, 880, 252], "confidence": 0.9, "strip": 2, "cut_left": True},
    # THE BUG FROM THE REAL PHOTO: silver car next to a white car, both near the cut at 300.
    # Pieces of the two cars overlap in the halo -> must still give 2 cars, not 1.
    {"type": "car", "box": [20, 900, 330, 1000], "confidence": 0.9, "strip": 0},                       # silver, whole
    {"type": "car", "box": [210, 902, 330, 998], "confidence": 0.8, "strip": 1, "cut_left": True},     # silver, cut piece
    {"type": "car", "box": [300, 905, 390, 995], "confidence": 0.7, "strip": 0, "cut_right": True},    # white, cut piece
    {"type": "car", "box": [300, 905, 480, 995], "confidence": 0.9, "strip": 1},                       # white, whole
    # car G: big, right in front, cut by the line at 300. Strip 0 saw half; the
    # whole-photo pass (strip -1) saw all of it -> 1 car with the full box
    {"type": "car", "box": [100, 602, 390, 798], "confidence": 0.5, "strip": 0, "cut_right": True},
    {"type": "car", "box": [100, 600, 500, 800], "confidence": 0.9, "strip": -1},
]

vehicles = merge_pieces(pieces)
for v in vehicles:
    print(f"{v['type']:4} box={v['box']}  seen by strips {v['strips']}")

assert len(vehicles) == 10, f"expected 10 vehicles (A-G, bus, silver, white), got {len(vehicles)}"
boxes = [v["box"] for v in vehicles]
assert [20, 900, 330, 1000] in boxes and [300, 905, 480, 995] in boxes, "silver / white joined wrongly"
assert [100, 600, 500, 800] in boxes, "big car G not joined with the whole-photo box"
bus = [v for v in vehicles if v["type"] == "bus"][0]
assert bus["box"] == [10, 100, 880, 252] and bus["strips"] == [0, 1, 2]
print(f"OK: {len(pieces)} pieces -> {len(vehicles)} vehicles, as calculated by hand")
