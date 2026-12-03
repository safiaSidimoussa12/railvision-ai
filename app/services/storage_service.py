"""File storage. The database stores paths RELATIVE to the storage root (portable, no absolute paths)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from app.utils.drawing import draw_detections


def _safe(stem: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem)[:80] or "image"


class StorageService:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        for sub in ("original_images", "processed_images", "reports"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    def save_original(self, src: str | Path, inspection_id: int) -> str:
        src = Path(src)
        rel = f"original_images/{inspection_id}_{_safe(src.stem)}{src.suffix.lower()}"
        shutil.copy2(src, self.root / rel)
        return rel

    def save_processed(self, image_rgb: np.ndarray, detections, inspection_id: int, stem: str) -> str:
        rel = f"processed_images/{inspection_id}_{_safe(stem)}.jpg"
        Image.fromarray(draw_detections(image_rgb, detections)).save(self.root / rel, quality=92)
        return rel

    def absolute(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root not in p.parents:  # path traversal guard
            raise ValueError(f"Path outside storage: {rel}")
        return p

    def delete(self, *rels: str | None) -> None:
        for rel in rels:
            if rel:
                try:
                    self.absolute(rel).unlink(missing_ok=True)
                except (OSError, ValueError):
                    pass
