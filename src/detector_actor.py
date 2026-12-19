"""One WORKER of the distributed version: a Ray ACTOR that loads YOLO once and keeps it.

An actor is a Python object that lives on one machine of the cluster. We create one per
worker; each loads the model ONCE, then checks strip after strip quickly.
"""
import socket

import numpy as np
import ray

from common.vision import decode_image, detect_vehicles, load_model

WARM_UP_SIZE = 64                                      # tiny blank picture for the first (slow) call


@ray.remote(num_cpus=1)                                # 1 worker = 1 CPU of the cluster
class CarDetector:
    def __init__(self):
        self.model = load_model()                      # the slow part, done once
        self.host = socket.gethostname()

    def warm_up(self):
        """First YOLO call is slow (it sets itself up): do it before any timing."""
        detect_vehicles(self.model, np.zeros((WARM_UP_SIZE, WARM_UP_SIZE, 3), np.uint8))
        return self.host

    def detect(self, image_bytes, x0=0, x1=None, strip=0):
        """Vehicles in columns [x0, x1) of the photo (strip -1 = whole photo), in full-photo pixels."""
        img = decode_image(image_bytes)
        height, width = img.shape[:2]
        cars = detect_vehicles(self.model, img, x0, x1, strip)
        return {"host": self.host, "strip": strip, "cars": cars, "width": width, "height": height}
