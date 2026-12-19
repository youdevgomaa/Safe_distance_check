"""Benchmark timings: one CSV row per run (benchmarks/results.csv)."""
import csv
from pathlib import Path

CSV_FIELDS = ["version", "workers", "run", "photos", "seconds"]


def append_csv(path, rows):
    """Add rows to the CSV; write the header first if the file is new or empty."""
    needs_header = not Path(path).exists() or Path(path).stat().st_size == 0
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if needs_header:
            writer.writeheader()
        writer.writerows(rows)
