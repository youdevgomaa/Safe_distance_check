# Failure log

## Failure: the distributed version was 2.4x SLOWER than serial, and gave a different answer

- **Symptom**: on our 4 sample photos (≈ 700 px wide):
  ```
  SERIAL:      4 photos in 1.50 s (1 process)
  DISTRIBUTED: 4 photos in 3.65 s on 6 workers
  FAIL  photo3.jpg: serial 19 vehicles / 5 pairs, distributed 17 / 2
  ```
  `tests/test_correctness.py` printed FAIL on 3 of 4 photos.

- **Hypotheses**:
  1. Ray overhead (sending the photo, starting tasks) is bigger than the work itself.
  2. The workers are not really running in parallel (all on one node, or waiting on each other).
  3. The two versions do not do the same work: the strip version runs a *different
     algorithm* than the serial one.

- **Tests**:
  1. Ray overhead: after the fix, the SAME tasks on 1 Ray worker take 10.27 s vs 10.52 s
     serial (22 photos, `benchmarks/results.csv`) → Ray's own cost is small, not the main cause.
  2. Printed which node ran each strip: `node0, node1, node2, node0, node1, node2` → really spread.
  3. Counted the YOLO calls: the old code cut every photo into **one strip per worker**
     (6 strips of only ≈ 150 px + 1 whole-photo pass = **7 YOLO calls per photo**), while
     serial made **1 call**. Each YOLO call has a fixed cost, so 7 tiny calls cost more than
     1 normal one. And the strip lines cut through cars: a car seen in two halves is
     detected slightly differently than a whole car → different vehicles → different pairs.

- **Root cause**: the *amount and shape of the work* depended on the number of workers.
  More workers = more, smaller strips = more total work and a different answer. That is
  wrong twice: distribution should split the SAME work, not create more of it.

- **Fix**: `plan_tasks(width)` in `src/common/tiles.py` decides the tasks from the
  **photo only**: a small photo (< 2048 px wide) is 1 task (the whole photo); only a big
  photo is cut into 1024 px strips (+ halo + whole-photo pass). The serial version runs
  the same tasks one after the other; the distributed version spreads them over the
  workers (round-robin over all tasks of all photos).

- **Verification**:
  ```
  $ docker compose exec node0 python tests/test_correctness.py data/local
  PASS  big_mosaic.jpg: serial 86 vehicles / 7 too-close pairs, distributed 86 / 7
  PASS  photo1.jpg: serial 49 vehicles / 3 too-close pairs, distributed 49 / 3
  PASS  photo2.jpg: serial 20 vehicles / 1 too-close pairs, distributed 20 / 1
  PASS  photo3.jpg: serial 19 vehicles / 5 too-close pairs, distributed 19 / 5
  PASS  photo4.jpg: serial 52 vehicles / 10 too-close pairs, distributed 52 / 10
  PASS
  ```
  Exact match (same corners, same pairs, same distances). Benchmark on 22 photos:
  1 worker 10.27 s → 6 workers 5.19 s (1.98× faster).

- **AI use**: we used Claude (Anthropic) as a coding assistant. It proposed hypotheses 1–3
  and the "plan depends on the photo, not the workers" fix. We checked each hypothesis
  with the measurements above before accepting it; the fix was kept only after the
  correctness test printed PASS. Earlier the AI had also suggested that OpenCV threads
  caused the slow-down at 6 workers; we measured it (0.36 s → 1.06 s per YOLO call with
  6 workers busy, unchanged after limiting OpenCV to 1 thread) and **rejected** that
  explanation: the real limit is that all 3 nodes share one laptop's memory and caches
  (see README, Results).

## Other bugs we hit (short)
| Bug | Cause | Fix |
|---|---|---|
| All detectors started on node0 | workers had not joined Ray yet | `connect()` waits until all 3 nodes are alive |
| Ray put 2 detectors on the same node | default scheduling | pin each worker with `NodeAffinitySchedulingStrategy` |
| Highway photo: 2 cars found instead of 15 | small strips were ENLARGED to 1024 px; cars looked too big for the model | `model_size()` never enlarges, only shrinks |
| `ModuleNotFoundError: No module named 'src'` | an editor rewrote imports as `from src.x import` | plain imports + `PYTHONPATH=/app/src` |
