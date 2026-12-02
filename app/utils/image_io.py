from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


class InvalidImageError(ValueError):
    pass


def validate_image_path(path: str | Path) -> Path:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise InvalidImageError(f"File not found: {p.name}")
    if p.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise InvalidImageError(f"Unsupported format '{p.suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}")
    return p


def load_image_rgb(path: str | Path) -> np.ndarray:
    """Validate and load an image as an HxWx3 uint8 RGB array (never resized)."""
    p = validate_image_path(path)
    try:
        with Image.open(p) as im:
            im.verify()
        with Image.open(p) as im:
            return np.array(im.convert("RGB"))
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise InvalidImageError(f"Corrupt or unreadable image: {p.name}") from exc
