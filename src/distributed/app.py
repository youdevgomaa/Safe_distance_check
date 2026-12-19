"""Website (runs on node0): upload SATELLITE (straight-down) photos -> which cars are
closer than 1 m to the car in front / behind in the same lane?

    browser --upload--> node0 --Ray--> every worker checks one strip of every photo
            <--result page with red/green boxes-- node0 joins the pieces + distance math
"""
import base64
import time

import cv2
import numpy as np
import ray
from flask import Flask, render_template, request

from common.distance import SAFE_DISTANCE_M, nearest_gaps
from common.vision import decode_image
from distributed.cluster import check_photos, make_workers

WEB_WORKERS = 3              # one detector per machine for the website
MAX_FILES = 10
MAX_UPLOAD_MB = 20
RED, GREEN = (0, 0, 255), (0, 200, 0)   # OpenCV colors are (Blue, Green, Red)
WHITE, DARK = (255, 255, 255), (40, 30, 20)

app = Flask(__name__)                    # templates/ sits next to this file
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

# cpus_each=0: the website's detectors don't reserve CPUs, so `make bench` / `make test`
# can still get all 6 CPUs while the website is running (it is idle then).
workers = make_workers(WEB_WORKERS, cpus_each=0)


def cluster_info():
    """Machines in the Ray cluster right now (shown at the top of the page)."""
    return sorted(n["NodeManagerHostname"] for n in ray.nodes() if n["Alive"])


def page(status=200, **values):
    """Render the page with the values every view needs."""
    return render_template("index.html", limit=SAFE_DISTANCE_M, max_files=MAX_FILES,
                           max_mb=MAX_UPLOAD_MB, nodes=cluster_info(), **values), status


def label(img, text, x, y, font, color):
    """Text on a filled box, so it's readable on any photo. (x, y) = top-left."""
    stroke = 1 if font < 0.8 else 2                  # thin letters for small labels
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font, stroke)
    pad = h // 2 + 2
    cv2.rectangle(img, (x, y), (x + w, y + h + pad), color, -1)
    cv2.putText(img, text, (x, y + h + pad // 2), cv2.FONT_HERSHEY_SIMPLEX, font, WHITE, stroke)


def draw(image_bytes, rows, hosts):
    """Strip lines + which machine checked each strip, then red/green rotated vehicle boxes."""
    img = decode_image(image_bytes)
    height, width = img.shape[:2]
    thick = max(2, width // 400)                     # thicker lines on big photos
    font = max(0.4, width / 1600)                    # labels grow with the photo, small on small ones
    for k, host in enumerate(hosts):                 # strip k = machine hosts[k]
        start = k * width // len(hosts)
        if k > 0:
            cv2.line(img, (start, 0), (start, height), WHITE, max(1, thick // 2))
        label(img, f" {host} ", start + 6, height - int(40 * font), font * 0.7, DARK)
    for row in rows:
        color = RED if row["unsafe"] else GREEN
        cv2.polylines(img, [np.array(row["corners"], np.int32)], True, color, thick)
        top = min(row["corners"], key=lambda p: p[1])        # label above the highest corner
        label(img, f" {row['id']} ", max(top[0], 0), max(top[1] - int(32 * font), 0), font, color)
    ok, jpg = cv2.imencode(".jpg", img)
    return base64.b64encode(jpg.tobytes()).decode()


def car_rows(cars, unsafe):
    """One row per vehicle for the results table."""
    red = {p["a"] for p in unsafe} | {p["b"] for p in unsafe}
    nearest = nearest_gaps(cars)
    return [{"id": i, "type": car["type"], "confidence": int(car["confidence"] * 100),
             "corners": car["corners"], "nearest": nearest[i], "unsafe": i in red}
            for i, car in enumerate(cars)]


def check_uploads(files):
    """Bad files get an error card; good ones all go to the cluster together."""
    good, results = [], {}
    for f in files:
        data = f.read()
        try:
            decode_image(data)
            good.append((f.filename, data))
        except ValueError as err:
            results[f.filename] = {"name": f.filename, "error": str(err)}
    try:
        answers = check_photos(workers, good)
    except ray.exceptions.RayError as err:          # e.g. a machine died mid-way
        return [{"name": f.filename, "error": f"a machine failed while checking: {err}"} for f in files]
    for (name, data), r in zip(good, answers):
        rows = car_rows(r["vehicles"], r["unsafe"])
        hosts = r["hosts"] or [r["whole_host"]]     # small photo: 1 task, no strips
        results[name] = {**r, "name": name, "rows": rows, "image": draw(data, rows, hosts)}
    return [results[f.filename] for f in files]


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "GET":
        return page()
    files = [f for f in request.files.getlist("photos") if f.filename]
    if not files:
        return page(400, error="Choose at least one photo.")
    if len(files) > MAX_FILES:
        return page(400, error=f"At most {MAX_FILES} photos at once.")
    t0 = time.time()
    results = check_uploads(files)
    ok = [r for r in results if not r.get("error")]
    summary = {"photos": len(results), "seconds": round(time.time() - t0, 2),
               "vehicles": sum(len(r["rows"]) for r in ok),
               "unsafe_cars": sum(sum(row["unsafe"] for row in r["rows"]) for r in ok),
               "machines": sorted({h for r in ok for h in r["hosts"]})}
    return page(results=results, summary=summary)


@app.errorhandler(413)
def too_big(_):
    return page(413, error=f"Upload too big (max {MAX_UPLOAD_MB} MB in total).")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
