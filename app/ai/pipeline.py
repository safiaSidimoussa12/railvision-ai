"""Framework-independent inspection pipeline (no Qt imports)."""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from app.ai.interfaces import (DefectDetectionService, InferenceParams, InspectionResult,
                               RailSegmentationService)
from app.utils.image_io import InvalidImageError, load_image_rgb

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProgressEvent:
    index: int      # 0-based image index
    total: int
    image: str
    stage: str      # loading | segmentation | detection | done | failed
    message: str = ""


ProgressCallback = Callable[[ProgressEvent], None]


class InspectionPipelineService:
    def __init__(self, segmentation: RailSegmentationService | None, detection: DefectDetectionService,
                 params: InferenceParams | None = None, detection_input: str = "original"):
        if detection_input not in ("original", "masked"):
            raise ValueError("detection_input must be 'original' or 'masked'")
        self.segmentation, self.detection = segmentation, detection
        self.params = params or InferenceParams()
        self.detection_input = detection_input

    def run_segmentation(self, image: np.ndarray):
        if self.segmentation is None:
            return None  # segmentation stage disabled
        return self.segmentation.segment(image, self.params)

    def run_detection(self, image: np.ndarray, seg=None):
        """Runs the detector. Coordinates always refer to the original image: 'masked' mode
        zeroes pixels outside the rail mask but never crops or resizes."""
        det_image, mode, note = image, "original", ""
        if self.detection_input == "masked":
            mask = seg.combined_mask if seg is not None else None
            if mask is not None:
                det_image, mode = image * mask[..., None].astype(image.dtype), "masked"
            else:
                note = " Masked input requested but no rail mask available; used original image."
        result = self.detection.detect(det_image, self.params)
        result.input_mode, result.message = mode, result.message + note
        return result

    def inspect(self, image_path: str | Path, on_progress: ProgressCallback | None = None,
                index: int = 0, total: int = 1) -> InspectionResult:
        emit = on_progress or (lambda e: None)
        name = Path(image_path).name
        try:
            emit(ProgressEvent(index, total, name, "loading"))
            image = load_image_rgb(image_path)
            h, w = image.shape[:2]
            res = InspectionResult(str(image_path), (w, h))
            if self.segmentation is not None:
                emit(ProgressEvent(index, total, name, "segmentation"))
                res.segmentation = self.run_segmentation(image)
            emit(ProgressEvent(index, total, name, "detection"))
            res.detection = self.run_detection(image, res.segmentation)
            emit(ProgressEvent(index, total, name, "done"))
            return res
        except (InvalidImageError, RuntimeError) as exc:
            log.warning("Inspection failed for %s: %s", name, exc)
            emit(ProgressEvent(index, total, name, "failed", str(exc)))
            return InspectionResult(str(image_path), None, error=str(exc))

    def process_batch(self, paths: list[str | Path], on_progress: ProgressCallback | None = None,
                      cancel: threading.Event | None = None) -> list[InspectionResult]:
        results = []
        for i, p in enumerate(paths):
            if cancel is not None and cancel.is_set():
                break
            results.append(self.inspect(p, on_progress, i, len(paths)))
        return results

    @staticmethod
    def combine_results(results: list[InspectionResult]) -> dict:
        ok = [r for r in results if not r.error]
        return {"images": len(results), "failed": len(results) - len(ok),
                "defects": sum(len(r.detection.detections) for r in ok if r.detection),
                "models_available": all(r.detection and r.detection.model_available for r in ok) if ok else False}
