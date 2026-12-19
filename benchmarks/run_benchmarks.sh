#!/usr/bin/env bash
# E3: serial baseline + distributed on 1, 2, 4, 6 workers, 3 runs each -> results.csv
# E4: median per worker count -> speedup table + docs/speedup.png
# Run inside node0:  docker compose exec node0 bash benchmarks/run_benchmarks.sh data/sample
set -euo pipefail

PHOTOS="${1:-data/sample}"
RUNS=3
CSV=benchmarks/results.csv

: > "$CSV"                                    # start a fresh CSV (header is written by Python)
python src/serial/run_serial.py "$PHOTOS" --runs "$RUNS" --csv "$CSV"
for WORKERS in 1 2 4 6; do
    python src/distributed/run_distributed.py "$PHOTOS" --workers "$WORKERS" --runs "$RUNS" --csv "$CSV"
done
python benchmarks/plot_speedup.py "$CSV" docs/speedup.png
