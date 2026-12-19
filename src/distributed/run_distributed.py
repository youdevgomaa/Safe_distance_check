"""The distributed version from the command line (also used by the benchmark).

    python src/distributed/run_distributed.py data/sample --workers 6
    python src/distributed/run_distributed.py data/sample --workers 4 --runs 3 --csv benchmarks/results.csv
"""
import argparse
import statistics
import time

from common.photos import load_photos
from common.results import append_csv
from distributed.cluster import check_photos, make_workers


def timed_run(workers, photos):
    t0 = time.perf_counter()
    results = check_photos(workers, photos)
    return results, time.perf_counter() - t0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", default="data/sample")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--csv", help="append the timings to this CSV file")
    args = parser.parse_args()

    photos = load_photos(args.folder)
    workers = make_workers(args.workers)            # created + warmed up BEFORE the clock starts
    rows, results = [], None
    for run in range(1, args.runs + 1):
        results, seconds = timed_run(workers, photos)
        rows.append({"version": "distributed", "workers": args.workers, "run": run,
                     "photos": len(photos), "seconds": round(seconds, 3)})
        print(f"DISTRIBUTED: {len(photos)} photos in {seconds:.2f} s on {args.workers} workers (run {run})")
    for (name, _), r in zip(photos, results):
        print(f"{name}: {len(r['vehicles'])} vehicles, {len(r['unsafe'])} too-close pairs, "
              f"strips on {', '.join(r['hosts'])}")
    if args.runs > 1:
        print(f"median: {statistics.median(row['seconds'] for row in rows):.2f} s")
    if args.csv:
        append_csv(args.csv, rows)


if __name__ == "__main__":
    main()
