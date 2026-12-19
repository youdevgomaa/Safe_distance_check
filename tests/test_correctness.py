"""E2 - CORRECTNESS: the distributed answer must equal the serial answer.

    python tests/test_correctness.py data/sample

Both versions get the SAME photos, the SAME model and do the SAME tasks
(common/tiles.py plan_tasks):
  serial      = 1 process does the tasks one after the other   (src/serial/)
  distributed = the tasks are spread over 6 workers on 3 nodes  (src/distributed/)

Tolerance: none needed. Same crops into the same model give the same boxes, so we
demand an EXACT match: same vehicles (type + rotated corners) and the same too-close
pairs with the same distances. Prints PASS / FAIL per photo and in total.
"""
import sys

from common.photos import load_photos
from common.vision import load_model
from distributed.cluster import check_photos, make_workers
from serial.run_serial import check_photo

WORKERS = 6


def summary(result):
    """What must be equal: every vehicle's type + corners, every too-close pair + distance."""
    vehicles = [(c["type"], c["corners"]) for c in result["vehicles"]]
    pairs = [(p["a"], p["b"], p["distance_m"]) for p in result["unsafe"]]
    return vehicles, pairs


def main(folder):
    photos = load_photos(folder)
    model = load_model()
    serial = [check_photo(model, data) for _, data in photos]
    distributed = check_photos(make_workers(WORKERS), photos)
    all_ok = True
    for (name, _), s, d in zip(photos, serial, distributed):
        ok = summary(s) == summary(d)
        all_ok &= ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}: serial {len(s['vehicles'])} vehicles / "
              f"{len(s['unsafe'])} too-close pairs, distributed {len(d['vehicles'])} / {len(d['unsafe'])}")
    print("PASS" if all_ok else "FAIL")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/sample")
