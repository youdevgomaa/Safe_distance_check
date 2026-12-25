# Car safe-distance check on a 3-node Ray cluster

**Upload a straight-down (satellite / drone) photo of a road → see which cars are closer than
1 m to the car in front or behind them in the same lane. 1.98× faster on 6 workers, with
exactly the same answer as the serial version.**

![The website after checking one photo: red boxes are closer than 1 m](docs/screenshots/result.png)

*Photo: Biscuit Run Parking Lot, WebODM (OpenAerialMap uploader), CC BY 4.0, via OpenAerialMap; boxes added by our program.*

## 1. Team
SCx61 Distributed Computing · Faculty of Computers and AI, Benha University · Fall 2026

| Name | GitHub |
|---|---|
| Yossif Gomaa (team leader) | [@youdevgomaa](https://github.com/youdevgomaa) |
| Mohamed Ayman | [@mohamedalshafei88-design](https://github.com/mohamedalshafei88-design) |
| Mahmoud Yousry | [@MahmoudYousry4](https://github.com/MahmoudYousry4) |
| Mohamed Hany | [@mh2505299-png](https://github.com/mh2505299-png) |
| Mostafa Mohamed | [@Muztafa-del](https://github.com/Muztafa-del) |
| Ahmed Sameh | [@Ahmedsamehemam](https://github.com/Ahmedsamehemam) |

## 2. Demo
- Video (3:46, English narration and captions): [watch the demo on Google Drive](https://drive.google.com/file/d/1NoB_W76fHHHsrCFsu67Tj1bPCk-Sp01s/view)
- Screenshot of a result: `docs/screenshots/result.png`

## 3. The problem
Following too closely is a common cause of rear-end crashes. A city
that wants to check this from aerial photos needs to look at **thousands of photos with
dozens of cars each**: every photo needs a neural network (YOLO) pass, which took about
0.5 s of CPU per photo in our runs, and big satellite tiles need several passes. One process checks
the photos one by one; a cluster checks many at the same time.

## 4. Architecture
![architecture](docs/architecture.png)

- **node0** (Ray head) runs the website and the *driver*: it reads the photos, plans the
  tasks (`plan_tasks`: a small photo = 1 task; a big photo = 1024 px strips with a halo +
  a whole-photo pass), stores each photo once in Ray's object store (`ray.put`) and sends
  the tasks round-robin to the workers.
- **6 workers** = Ray actors (`CarDetector`), 2 per node, 1 CPU each. Each loads
  YOLOv8s-OBB **once** and returns the vehicles it finds as rotated boxes.
- **Back on node0**: pieces of the same vehicle (seen by two strips) are merged, then the
  distance math checks every pair in the same lane: gap < 1 m → red.
- **What moves**: photo references + strip coordinates → workers; lists of vehicles
  (type, corners) → node0.

## 5. Quick start
```bash
git clone https://github.com/youdevgomaa/Safe_distance_check.git && cd Safe_distance_check
docker compose up -d --build        # 3 nodes; first build downloads PyTorch + the model
make serial                         # E1: serial baseline on data/sample
make run                            # distributed version on 6 workers
make test                           # unit tests + E2 correctness (prints PASS)
make bench                          # E3/E4: results.csv + docs/speedup.png
docker compose down
```
Website: open http://localhost:8000 and upload photos. Other photos: `make run PHOTOS=data/raw`.

## 6. Results
22 photos (20 small ≈ 700 px + 2 big mosaics of 3208 px), 3 runs each, median:

| Version | Workers | Time (s) | Speedup | Efficiency |
|---|---|---|---|---|
| serial | 1 | 10.52 | – | – |
| distributed | 1 | 10.27 | 1.00× | 100% |
| distributed | 2 | 7.35 | 1.40× | 70% |
| distributed | 4 | 5.69 | 1.80× | 45% |
| distributed | 6 | 5.19 | **1.98×** | 33% |

![speedup](docs/speedup.png)

**Why it stops scaling:** all 3 "nodes" are Docker containers on **one laptop**. They
share its memory bandwidth and caches. We measured one YOLO call: **0.36 s with 1 worker
busy, 0.64 s with 3, 1.06 s with 6** — the CPUs are all busy (≈ 650% CPU in
`docker stats`) but each one waits on the same memory. On real separate machines each
node would bring its own memory, so the speedup should be much closer to the ideal line.

## 7. Correctness
`tests/test_correctness.py` runs both versions on the same photos with the same model and
the **same tasks** (serial one after the other, distributed spread over 6 workers) and
demands an **exact match**: same vehicles (type + rotated corners) and the same too-close
pairs with the same distances. Result: **PASS** on all photos, including a 3208 px photo
that takes the strip + merge path. The distance math and the strip merging also have
hand-calculated tests (`tests/test_distance.py`, `tests/test_tiles.py`).

## 8. What broke and how we fixed it
Our first distributed version was **2.4× slower** than serial and gave a **different
answer**: it cut every photo into one strip per worker, so more workers meant more (and
smaller) YOLO calls and cars cut in half. Fix: the task plan now depends only on the
photo. Full report: [docs/FAILURE_LOG.md](docs/FAILURE_LOG.md).

## 9. Our extension
1. **Rotated boxes + same-lane rule:** a satellite-trained model (YOLOv8s-OBB) gives each
   car's real footprint; only the car in front/behind in the same lane counts (same
   direction ±20°, centres < 1.75 m apart sideways).
2. **Adaptive strips with halo and cut-aware merging** for big photos, measured: always
   cutting small photos made the distributed run 2.4× slower (3.65 s vs 1.50 s), so
   small photos are now 1 task.

## 10. Limitations and next steps
- Speedup is limited by the shared laptop (section 6); a real multi-machine run is next.
- Distances are estimates from one photo: the scale comes from a car's length (≈ 4.5 m).
  In satellite photos 1 px ≈ 0.3–0.5 m, so a 1 m gap is only 2–3 px wide.
- The model misses some vehicles (e.g. snow-covered cars, large trucks).
- The same-lane rule can miss a car that is changing lanes or on a sharp curve.
- The rule is meant for traffic lanes: in parking lots, cars parked nose to nose are marked
  red too (e.g. `costco_opening_day.jpg`).

## 11. Tech stack
Python 3.11 · Docker 29 + Docker Compose · Ray 2.60.0 · Ultralytics 8.4.243 (YOLOv8s-OBB)
· PyTorch 2.16.0 (CPU) · OpenCV 5.1 · Shapely 2.2 · Flask 3.1 · Matplotlib 3.11

## 12. Acknowledgements
SCx61 Distributed Computing, Faculty of Computers and AI, Benha University — instructor
and TA. YOLOv8-OBB by Ultralytics, trained on the DOTA dataset. Photo credits:
`data/sample/CREDITS.md`. LinkedIn post: [read it here](https://lnkd.in/p/dDmcGe6e).
