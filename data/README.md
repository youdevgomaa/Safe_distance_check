# Data

**Input:** straight-down photos of roads or parking lots (satellite tiles or a drone
pointing straight down), `.jpg` / `.png` / `.webp`. No labels are needed: the program
finds the vehicles itself.

| Folder | What | In Git? |
|---|---|---|
| `sample/` | a few small photos (< 5 MB in total) so `make run`, `make test` and the demo work offline | yes |
| `raw/` | bigger photo sets fetched by `download.sh` (for benchmarks) | no (`.gitignore`) |
| `local/` | your own private test photos | no (`.gitignore`) |

## Licence rule
Only put photos in `sample/` that we may publish: photos we took ourselves, or photos
with a free licence (CC0, CC BY, CC BY-SA, public domain). Write every photo's source,
author and licence in `sample/CREDITS.md`. Stock photos with watermarks are NOT allowed.

## Where the sample photos come from
The 4 photos in `sample/` are crops of CC BY 4.0 drone maps from
[OpenAerialMap](https://openaerialmap.org) (credits in `sample/CREDITS.md`).
`fetch_oam.py` rebuilds them from map tiles; each line of `oam_sources.txt` is one area
(`name zoom west south east north tile-url`). With the cluster running:

```bash
docker compose exec node0 python data/fetch_oam.py                 # -> data/sample/
docker compose exec node0 python data/fetch_oam.py --out data/raw  # e.g. a bigger list
```

## Fetch bigger sets
For single photo files, put one line per photo in `sources.txt` (`<url> <file-name>`), then:

```bash
bash data/download.sh
```

## Benchmark input used for `benchmarks/results.csv`
22 photos: 20 small (≈ 700 × 415 px, about 20–55 vehicles each) and 2 big mosaics
(3208 × 621 px, 86 vehicles each, which take the strip path).
