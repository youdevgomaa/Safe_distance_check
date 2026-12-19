"""E4: results.csv -> speedup table (printed) + docs/speedup.png.

    python benchmarks/plot_speedup.py benchmarks/results.csv docs/speedup.png

Speedup(N)    = T(1 worker) / T(N workers)      (median of the runs)
Efficiency(N) = Speedup(N) / N
"""
import csv
import statistics
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")                         # no screen inside Docker: draw straight to a file
import matplotlib.pyplot as plt


def medians(csv_path):
    """{('serial'|'distributed', workers): median seconds}"""
    times = defaultdict(list)
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            times[(row["version"], int(row["workers"]))].append(float(row["seconds"]))
    return {key: statistics.median(values) for key, values in times.items()}


def main(csv_path, png_path):
    med = medians(csv_path)
    workers = sorted(n for version, n in med if version == "distributed")
    base = med[("distributed", 1)]
    print(f"serial baseline: {med[('serial', 1)]:.2f} s")
    print(f"{'workers':>7} {'time (s)':>9} {'speedup':>8} {'efficiency':>10}")
    speedups = []
    for n in workers:
        speedup = base / med[("distributed", n)]
        speedups.append(speedup)
        print(f"{n:>7} {med[('distributed', n)]:>9.2f} {speedup:>7.2f}x {speedup / n:>9.0%}")

    plt.figure(figsize=(6, 4))
    plt.plot(workers, workers, "--", color="gray", label="ideal (N x faster)")
    plt.plot(workers, speedups, "o-", color="#2563eb", label="measured")
    for n, s in zip(workers, speedups):
        plt.annotate(f"{s:.2f}x", (n, s), textcoords="offset points", xytext=(0, 8), ha="center")
    plt.xlabel("workers (1 CPU each, spread over 3 nodes)")
    plt.ylabel("speedup vs 1 worker")
    plt.title("Car safe-distance check: speedup")
    plt.xticks(workers)
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(png_path, dpi=150)
    print(f"chart saved: {png_path}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
