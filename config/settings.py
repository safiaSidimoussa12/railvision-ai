"""Central configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


def _f(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    seg_model_path: Path = field(default_factory=lambda: Path(_f(
        "RAIL_SEG_MODEL_PATH", "Models/rails_segmentation_yolov11/weights/best.pt")))
    det_model_path: Path = field(default_factory=lambda: Path(_f(
        "RAIL_DET_MODEL_PATH", "Models/rails_defect_yolov11/weights/best.pt")))
    confidence: float = field(default_factory=lambda: float(_f("RAIL_CONFIDENCE", "0.25")))
    image_size: int = field(default_factory=lambda: int(_f("RAIL_IMAGE_SIZE", "640")))
    device: str = field(default_factory=lambda: _f("RAIL_DEVICE", "auto"))  # auto|cpu|cuda:0
    # "original": detector sees the untouched image.
    # "masked": pixels outside the rail mask are zeroed (same size, so bbox coordinates stay valid).
    detection_input: str = field(default_factory=lambda: _f("RAIL_DETECTION_INPUT", "original"))
    storage_dir: Path = field(default_factory=lambda: Path(_f("RAIL_STORAGE_DIR", "storage")))
    database_url: str = field(default_factory=lambda: _f("RAIL_DATABASE_URL", ""))
    # JSON file: {"crack": "high", ...}. Severity is NOT inferred from confidence.
    severity_map_path: Path | None = field(default_factory=lambda: (
        Path(p) if (p := _f("RAIL_SEVERITY_MAP", "")) else None))

    def severity_map(self) -> dict[str, str]:
        if self.severity_map_path and self.severity_map_path.is_file():
            return json.loads(self.severity_map_path.read_text(encoding="utf-8"))
        return {}


def load_env_file(path: str | Path = ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines). Never overrides variables already set."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_settings() -> Settings:
    load_env_file()
    return Settings()
