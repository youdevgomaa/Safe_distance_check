"""The distributed version (Ray): spread ALL the tasks of ALL photos over the workers.

    tasks = for every photo, plan_tasks(width) (common/tiles.py):
            small photo -> 1 task (whole photo); big photo -> strips (+ halo) + whole pass
    task 0 -> worker 0, task 1 -> worker 1, ... (round-robin), all running at the same time
    -> pieces back -> merge pieces into vehicles -> distance math (same lane, < 1 m)

The serial version does the SAME tasks one after the other: same answer, less waiting.

Used by the website (app.py), the command line (run_distributed.py), the correctness
test and the benchmark, so they all run exactly the same distributed code.
"""
import time

import ray
from ray.util.scheduling_strategies import NodeAffinitySchedulingStrategy

from common.distance import find_unsafe
from common.tiles import WHOLE, merge_pieces, plan_tasks
from common.vision import decode_image
from distributed.detector_actor import CarDetector

NODES = 3                    # node0 + node1 + node2
WAIT_FOR_NODES_S = 120       # how long to wait for the workers to join


def connect():
    """Join the running Ray cluster and wait until every machine is there.
    Returns the machine IDs, sorted by name (node0, node1, node2)."""
    if not ray.is_initialized():
        ray.init(address="auto", logging_level="ERROR")
    deadline = time.time() + WAIT_FOR_NODES_S
    while True:                                      # started != ready: wait for the workers
        nodes = sorted((n for n in ray.nodes() if n["Alive"]), key=lambda n: n["NodeManagerHostname"])
        if len(nodes) >= NODES or time.time() > deadline:
            return [n["NodeID"] for n in nodes]
        time.sleep(2)


def make_workers(count, cpus_each=1):
    """`count` detectors, spread round-robin over the machines: worker k -> machine k % 3.
    Pinned (NodeAffinity), because Ray alone may put several on the same machine."""
    node_ids = connect()
    workers = [CarDetector.options(num_cpus=cpus_each, scheduling_strategy=NodeAffinitySchedulingStrategy(
               node_id=node_ids[k % len(node_ids)], soft=False)).remote() for k in range(count)]
    ray.get([w.warm_up.remote() for w in workers])   # model loaded + first call done
    return workers


def launch(workers, image_bytes, first_task):
    """Start every task of one photo, without waiting (.remote() returns at once).
    Task number t goes to worker t % N (round-robin over all tasks of all photos)."""
    width = decode_image(image_bytes).shape[1]       # also rejects non-images early
    photo = ray.put(image_bytes)                     # stored ONCE in Ray's object store; all tasks share it
    return [workers[(first_task + i) % len(workers)].detect.remote(photo, x0, x1, strip)
            for i, (x0, x1, strip) in enumerate(plan_tasks(width))]


def collect(refs):
    """Wait for one photo's answers, join the pieces, check the distances."""
    parts = ray.get(refs)
    pieces = [car for part in parts for car in part["cars"]]
    cars = merge_pieces(pieces)                      # same vehicle seen by 2 strips -> 1 vehicle
    return {"vehicles": cars, "unsafe": find_unsafe(cars), "pieces": len(pieces),
            "hosts": [p["host"] for p in parts if p["strip"] != WHOLE],      # one per strip
            "whole_host": next((p["host"] for p in parts if p["strip"] == WHOLE), None)}


def check_photos(workers, photos):
    """Week 5 rule: launch EVERY photo's tasks first, collect afterwards (all run in parallel)."""
    launched, next_task = [], 0
    for _, data in photos:
        refs = launch(workers, data, next_task)
        launched.append(refs)
        next_task += len(refs)
    return [collect(refs) for refs in launched]
