"""E1 - SERIAL BASELINE: the whole job in ONE plain Python process, no Ray, no strips.

    python src/serial/run_serial.py data/sample
    python src/serial/run_serial.py data/sample --runs 3 --csv benchmarks/results.csv

For every photo: do its tasks (plan_tasks: the whole photo, or strips for a big photo)
ONE AFTER THE OTHER, join the pieces, then check which vehicles are closer than 1 m to
the car in front / behind in the same lane. The distributed version does exactly the
same tasks, spread over the workers, so it must give the same answer
(tests/test_correctness.py).
"""
import argparse
import statistics
import time

from common.distance import find_unsafe
from common.photos import load_photos
from common.results import append_csv
from common.tiles import merge_pieces, plan_tasks
from common.vision import decode_image, detect_vehicles, load_model


def check_photo(model, image_bytes):
    """One photo -> its vehicles (left to right) and the too-close pairs."""
    img = decode_image(image_bytes)
    pieces = [car for x0, x1, strip in plan_tasks(img.shape[1])     # one task after the other
              for car in detect_vehicles(model, img, x0, x1, strip)]
    cars = merge_pieces(pieces)                         # same vehicle seen by 2 strips -> 1 vehicle
    return {"vehicles": cars, "unsafe": find_unsafe(cars)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", default="data/sample")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--csv", help="append the timings to this CSV file")
    args = parser.parse_args()

    photos = load_photos(args.folder)
    model = load_model()                                # loading is not part of the timed work
    check_photo(model, photos[0][1])                    # warm-up: the first YOLO call is slow
    rows, results = [], []
    for run in range(1, args.runs + 1):
        t0 = time.perf_counter()
        results = [(name, check_photo(model, data)) for name, data in photos]
        seconds = time.perf_counter() - t0
        rows.append({"version": "serial", "workers": 1, "run": run,
                     "photos": len(photos), "seconds": round(seconds, 3)})
        print(f"SERIAL: {len(photos)} photos in {seconds:.2f} s (1 process, run {run})")
    for name, r in results:
        print(f"{name}: {len(r['vehicles'])} vehicles, {len(r['unsafe'])} too-close pairs")
    if args.runs > 1:
        print(f"median: {statistics.median(row['seconds'] for row in rows):.2f} s")
    if args.csv:
        append_csv(args.csv, rows)


if __name__ == "__main__":
    main()
