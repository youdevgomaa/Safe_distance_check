OVERLAP_FRACTION = 0.10
SAME_ROW_IOU = 0.6
SAME_BOX_IOU = 0.5
EDGE_TOLERANCE_PX = 12
EDGE_TOLERANCE_FRACTION = 0.10


def split_columns(width, parts):
    """Cut [0, width) into `parts` strips. Returns (x0, x1) for each, halo included."""
    halo = int(width * OVERLAP_FRACTION)
    strips = []
    for k in range(parts):
        own_start = k * width // parts
        own_end = (k + 1) * width // parts
        strips.append((max(0, own_start - halo), min(width, own_end + halo)))
    return strips


def _range_overlap(a1, a2, b1, b2):
    return max(0, min(a2, b2) - max(a1, b1))


def _iou(a, b):
    """How much two boxes are the same box: shared area / total area (0..1)."""
    ax1, ay1, ax2, ay2 = a["box"]
    bx1, by1, bx2, by2 = b["box"]
    shared = _range_overlap(ax1, ax2, bx1, bx2) * _range_overlap(ay1, ay2, by1, by2)
    total = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - shared
    return shared / total if total > 0 else 0.0


def _is_cut(car):
    return car.get("cut_left", False) or car.get("cut_right", False)


def _continues(q, p, side):
    """Is q on that side of p? (the whole-photo pass, strip -1, is on every side)"""
    if q["strip"] < 0:
        return True
    return q["strip"] < p["strip"] if side == "cut_left" else q["strip"] > p["strip"]


def _edges_agree(a, b):
    """Checks that a and b are really two views of ONE vehicle.

    1. Uncut sides: if NEITHER piece was cut on a side, both show the vehicle's real end
       there, so those edges must line up. (The silver car's piece ends at x=520 -> it
       joins the box that also ends at 520, not the white car next to it ending at 775.)
    2. Cut sides: the piece that continues a cut piece must reach PAST the cut,
       like the real other half of a car does."""
    tol = max(
        EDGE_TOLERANCE_PX,
        EDGE_TOLERANCE_FRACTION
        * min(a["box"][2] - a["box"][0], b["box"][2] - b["box"][0]),
    )
    for side, index in (("cut_left", 0), ("cut_right", 2)):
        if not a.get(side, False) and not b.get(side, False):
            if abs(a["box"][index] - b["box"][index]) > tol:
                return False
    for p, q in ((a, b), (b, a)):
        if (
            p.get("cut_left")
            and _continues(q, p, "cut_left")
            and q["box"][0] > p["box"][0] + tol
        ):
            return False
        if (
            p.get("cut_right")
            and _continues(q, p, "cut_right")
            and q["box"][2] < p["box"][2] - tol
        ):
            return False
    return True


def same_vehicle(a, b):
    """Two pieces from DIFFERENT strips are one vehicle if:
    - they are (almost) the same box: both strips saw all of the vehicle, or
    - one was CUT by its strip edge, they cover the same rows, and their uncut edges agree.
    Two whole, uncut boxes that merely overlap are two vehicles (one behind the other).
    """
    if a["strip"] == b["strip"]:
        return False
    if _iou(a, b) >= SAME_BOX_IOU:
        return True
    if not (_is_cut(a) or _is_cut(b)):
        return False
    ax1, ay1, ax2, ay2 = a["box"]
    bx1, by1, bx2, by2 = b["box"]
    if _range_overlap(ax1, ax2, bx1, bx2) == 0:
        return False
    rows_shared = _range_overlap(ay1, ay2, by1, by2)
    rows_total = max(ay2, by2) - min(ay1, by1)
    if rows_total == 0 or rows_shared / rows_total < SAME_ROW_IOU:
        return False
    return _edges_agree(a, b)


def _shape(group, box):
    """The rotated shape of the joined vehicle: taken from a piece that saw ALL of it
    (not cut). If every piece was cut, fall back to the upright box around them all."""
    whole = [c for c in group if not _is_cut(c) and "corners" in c]
    if whole:
        return max(whole, key=lambda c: c["confidence"])["corners"]
    x1, y1, x2, y2 = box
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def _join(group):
    """One vehicle from its pieces: the box around all pieces, the surest label."""
    best = max(group, key=lambda c: c["confidence"])
    box = [
        min(c["box"][0] for c in group),
        min(c["box"][1] for c in group),
        max(c["box"][2] for c in group),
        max(c["box"][3] for c in group),
    ]
    return {
        "type": best["type"],
        "confidence": best["confidence"],
        "box": box,
        "corners": _shape(group, box),
        "strips": sorted({c["strip"] for c in group}),
    }


def merge_pieces(cars):
    """Group the pieces that belong to one vehicle, return one entry per vehicle."""
    groups = []
    for car in cars:
        matches = [g for g in groups if any(same_vehicle(car, m) for m in g)]
        joined = [car] + [m for g in matches for m in g]
        groups = [g for g in groups if g not in matches] + [joined]
    vehicles = [_join(g) for g in groups]
    return sorted(vehicles, key=lambda v: v["box"][0])


STRIP_WIDTH = 1024
WHOLE = -1


def plan_tasks(width):
    """The work for one photo, as (x0, x1, strip) tasks. Depends ONLY on the photo, so the
    serial and distributed versions do exactly the same tasks (and get the same answer).

    - small photo (< 2 x 1024 px wide): 1 task, the whole photo. Cutting it would only add
      work: every YOLO call has a fixed cost, and tiny strips are mostly halo.
    - big photo (e.g. a 4000 px satellite tile): one strip per 1024 px (+ halo), so YOLO
      sees every part at full detail, + 1 whole-photo task for vehicles cut by a strip line.
    """
    parts = width // STRIP_WIDTH
    if parts < 2:
        return [(0, None, WHOLE)]
    strips = [(x0, x1, k) for k, (x0, x1) in enumerate(split_columns(width, parts))]
    return strips + [(0, None, WHOLE)]
