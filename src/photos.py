"""Read the input photos from a folder (the same input for the serial and distributed runs)."""
from pathlib import Path

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def load_photos(folder):
    """All photos in `folder`, sorted by name, as (name, bytes). Fails clearly if there are none."""
    paths = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in PHOTO_TYPES)
    if not paths:
        raise SystemExit(f"no photos (.jpg/.png/.webp) found in {folder}")
    return [(p.name, p.read_bytes()) for p in paths]
