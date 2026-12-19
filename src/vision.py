"""Find vehicles in a straight-down (satellite / drone) photo. Used by BOTH versions:
the serial baseline calls it once per photo, each distributed worker calls it per strip.

Model: YOLOv8s-OBB, trained on satellite and aerial photos (DOTA dataset).
OBB = Oriented Bounding Box: a ROTATED rectangle that hugs the car's body, even when
the car is diagonal. Seen from straight above, that rectangle IS the car's footprint.
"""
import cv2
import numpy as np
from ultralytics import YOLO

MODEL_PATH = "/models/yolov8s-obb.pt"                  # baked into the Docker image
MAX_IMAGE_SIZE = 1024                                  # big pictures are shrunk to this (DOTA training size)
SIZE_STEP = 32                                         # YOLO wants sizes in steps of 32 px
MIN_CONFIDENCE = 0.4                                   # ignore weak guesses
CUT_MARGIN_PX = 4                                      # box this close to a strip edge = cut off

# 1 thread per worker (OpenCV would start 8 in every worker), so 1 worker = 1 CPU, the
# same rule PyTorch gets from OMP_NUM_THREADS=1 in docker-compose.yml.
cv2.setNumThreads(1)
VEHICLES = {"small vehicle": "car", "large vehicle": "truck"}   # DOTA class names -> our types


def load_model():
    """Slow (a few seconds): do it ONCE per process, then reuse the model."""
    return YOLO(MODEL_PATH)


def decode_image(image_bytes):
    """Uploaded file bytes -> image array. Fails clearly if it's not an image."""
    img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("file is not a valid image")
    return img


def model_size(picture):
    """Size YOLO should look at: the picture's own size. Never ENLARGE (enlarged cars look
    bigger than the satellite cars the model learned, and it misses them); only shrink
    big pictures to MAX_IMAGE_SIZE."""
    longest = max(picture.shape[:2])
    return min(MAX_IMAGE_SIZE, -(-longest // SIZE_STEP) * SIZE_STEP)     # round UP to a step


def detect_vehicles(model, img, x0=0, x1=None, strip=-1):
    """Vehicles in columns [x0, x1) of the photo (default: the whole photo).
    Boxes come back in FULL-photo pixels, so strips can be joined later."""
    width = img.shape[1]
    x1 = width if x1 is None else x1
    crop = img[:, x0:x1]
    obb = model(crop, imgsz=model_size(crop), verbose=False)[0].obb
    cars = []
    for corners, box, cls, conf in zip(obb.xyxyxyxy.tolist(), obb.xyxy.tolist(),
                                       obb.cls.tolist(), obb.conf.tolist()):
        name = model.names[int(cls)]
        if name not in VEHICLES or conf < MIN_CONFIDENCE:
            continue
        bx1, by1, bx2, by2 = box                       # upright box around the rotated one
        # cut_left / cut_right = the box touches that INNER edge of the strip, so the
        # rest of the vehicle is in the neighbour's strip (edges of the photo don't count)
        cut_left = x0 > 0 and bx1 <= CUT_MARGIN_PX
        cut_right = x1 < width and bx2 >= (x1 - x0) - CUT_MARGIN_PX
        cars.append({"type": VEHICLES[name], "cut_left": cut_left, "cut_right": cut_right,
                     # shift x back by x0: strip pixels -> full-photo pixels
                     "box": [round(bx1 + x0), round(by1), round(bx2 + x0), round(by2)],
                     "corners": [[round(x + x0), round(y)] for x, y in corners],
                     "confidence": round(conf, 2),
                     "strip": strip})
    return cars
