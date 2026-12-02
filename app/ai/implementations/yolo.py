"""Ultralytics YOLO implementations. Imports are lazy so the app starts without torch."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from app.ai.interfaces import (DefectDetectionService, Detection, DetectionResult, InferenceParams,
                               ModelUnavailableError, RailSegmentationService, SegmentationResult)

log = logging.getLogger(__name__)


def _resolve_device(device: str) -> str:
    if device != "auto":
        return device
    try:
        import torch
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _load(path: Path, expected_task: str):
    if not path.is_file():
        raise ModelUnavailableError(f"Model file not found: {path}")
    try:
        from ultralytics import YOLO
        model = YOLO(str(path))
    except Exception as exc:  # corrupt file, missing dependency...
        raise ModelUnavailableError(f"Failed to load {path}: {exc}") from exc
    if getattr(model, "task", None) != expected_task:
        raise ModelUnavailableError(
            f"{path} is a '{model.task}' model, expected '{expected_task}'.")
    return model


class YoloRailSegmentationService(RailSegmentationService):
    def __init__(self, model_path: Path):
        self._path, self._model = Path(model_path), None
        self._last = SegmentationResult(False, [], "Model not loaded.")

    def load_model(self) -> None:
        self._model = _load(self._path, "segment")

    def is_model_available(self) -> bool: return self._model is not None

    def segment(self, image: np.ndarray, params: InferenceParams) -> SegmentationResult:
        if self._model is None:
            raise ModelUnavailableError("Segmentation model not loaded.")
        h, w = image.shape[:2]
        # Ultralytics expects BGR for numpy input; our pipeline uses RGB.
        r = self._model.predict(image[..., ::-1], conf=params.confidence, imgsz=params.image_size,
                                iou=params.iou, device=_resolve_device(params.device), verbose=False)[0]
        masks: list[np.ndarray] = []
        if r.masks is not None:
            for poly in r.masks.xy:  # polygons in original-image pixels
                canvas = Image.new("L", (w, h), 0)
                if len(poly) >= 3:
                    ImageDraw.Draw(canvas).polygon([tuple(p) for p in poly], fill=1)
                masks.append(np.array(canvas, dtype=bool))
        self._last = SegmentationResult(True, masks, f"{len(masks)} rail region(s).")
        return self._last

    def get_masks(self) -> list[np.ndarray]: return self._last.masks

    def release_resources(self) -> None:
        self._model = None
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass


class YoloDefectDetectionService(DefectDetectionService):
    def __init__(self, model_path: Path):
        self._path, self._model = Path(model_path), None
        self._last: DetectionResult | None = None

    def load_model(self) -> None:
        self._model = _load(self._path, "detect")

    def is_model_available(self) -> bool: return self._model is not None

    def detect(self, image: np.ndarray, params: InferenceParams) -> DetectionResult:
        if self._model is None:
            raise ModelUnavailableError("Detection model not loaded.")
        r = self._model.predict(image[..., ::-1], conf=params.confidence, imgsz=params.image_size,
                                iou=params.iou, device=_resolve_device(params.device), verbose=False)[0]
        names = r.names
        dets = [Detection(int(c), str(names[int(c)]), float(s), tuple(float(v) for v in b))
                for b, s, c in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())]
        self._last = DetectionResult(True, dets, "original", f"{len(dets)} detection(s).")
        return self._last

    def get_predictions(self) -> DetectionResult | None: return self._last

    def release_resources(self) -> None:
        self._model = None
