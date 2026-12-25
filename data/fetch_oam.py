"""Rebuild straight-down photos from OpenAerialMap map tiles.

Each line of oam_sources.txt names an area (west, south, east, north in degrees) and a
tile URL. The script downloads every 256 x 256 tile that covers the area at the given
zoom, glues them into one picture, crops it to the area and saves <name>.jpg.

Run it inside the cluster (it needs OpenCV + NumPy):
    docker compose exec node0 python data/fetch_oam.py            # -> data/sample/
    docker compose exec node0 python data/fetch_oam.py --out data/raw
"""
import argparse
import math
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

TILE_PX = 256
JPEG_QUALITY = 88
USER_AGENT = "scx61-safe-distance/1.0 (student project)"
TIMEOUT_S = 60
ATTEMPTS = 4
RETRY_WAIT_S = 3
HERE = Path(__file__).resolve().parent


def lonlat_to_pixel(lon, lat, zoom):
    """Web-Mercator: degrees -> global pixel position at this zoom."""
    size = TILE_PX * 2 ** zoom
    x = (lon + 180.0) / 360.0 * size
    lat_rad = math.radians(lat)
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * size
    return x, y


def fetch_tile(url):
    """One tile. The tile server draws tiles on demand and sometimes stalls: retry."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                data = response.read()
            break
        except (TimeoutError, OSError) as error:
            if attempt == ATTEMPTS:
                raise RuntimeError(f"tile failed {ATTEMPTS} times: {url}") from error
            time.sleep(RETRY_WAIT_S * attempt)
    tile = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if tile is None:
        raise ValueError(f"not an image: {url}")
    return tile


def build_photo(zoom, west, south, east, north, url_template):
    x0, y0 = lonlat_to_pixel(west, north, zoom)
    x1, y1 = lonlat_to_pixel(east, south, zoom)
    tx0, ty0 = int(x0 // TILE_PX), int(y0 // TILE_PX)
    tx1, ty1 = int(x1 // TILE_PX), int(y1 // TILE_PX)

    canvas = np.zeros(((ty1 - ty0 + 1) * TILE_PX, (tx1 - tx0 + 1) * TILE_PX, 3), np.uint8)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            tile = fetch_tile(url_template.format(z=zoom, x=tx, y=ty))
            row, col = (ty - ty0) * TILE_PX, (tx - tx0) * TILE_PX
            canvas[row:row + TILE_PX, col:col + TILE_PX] = tile[:TILE_PX, :TILE_PX]

    left, top = int(x0 - tx0 * TILE_PX), int(y0 - ty0 * TILE_PX)
    right, bottom = int(x1 - tx0 * TILE_PX), int(y1 - ty0 * TILE_PX)
    tiles = (tx1 - tx0 + 1) * (ty1 - ty0 + 1)
    return canvas[top:bottom, left:right], tiles


def read_sources(path):
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, zoom, west, south, east, north, url = line.split()
        yield name, int(zoom), float(west), float(south), float(east), float(north), url


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", type=Path, default=HERE / "oam_sources.txt")
    parser.add_argument("--out", type=Path, default=HERE / "sample")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for name, zoom, west, south, east, north, url in read_sources(args.sources):
        photo, tiles = build_photo(zoom, west, south, east, north, url)
        target = args.out / f"{name}.jpg"
        cv2.imwrite(str(target), photo, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        size_kb = target.stat().st_size // 1024
        print(f"{target}: {photo.shape[1]} x {photo.shape[0]} px from {tiles} tiles, {size_kb} KB")


if __name__ == "__main__":
    main()
