from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class InferenceParams:
    confidence: float = 0.25
    image_size: int = 640
    iou: float = 0.7
    device: str = "auto"


@dataclass
class SegmentationResult:
    model_available: bool
    masks: list[np.ndarray] = field(default_factory=list)  # HxW bool, same size as input image
    message: str = ""

    @property
    def combined_mask(self) -> np.ndarray | None:
        if not self.masks:
            return None
        return np.logical_or.reduce(self.masks)


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]  # pixels, original image coordinates


@dataclass
class DetectionResult:
    model_available: bool
    detections: list[Detection] = field(default_factory=list)
    input_mode: str = "original"  # what the detector actually received
    message: str = ""


@dataclass
class InspectionResult:
    image_path: str
    image_size: tuple[int, int] | None  # (width, height)
    segmentation: SegmentationResult | None = None
    detection: DetectionResult | None = None
    error: str | None = None

    @property
    def status(self) -> str:
        return "failed" if self.error else "completed"
