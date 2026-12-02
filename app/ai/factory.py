"""Builds the pipeline. Each stage falls back to its mock independently (never silently:
the reason is logged and exposed through `warnings`)."""
from __future__ import annotations

import logging

from app.ai.implementations.mock import MockDefectDetectionService, MockRailSegmentationService
from app.ai.implementations.yolo import YoloDefectDetectionService, YoloRailSegmentationService
from app.ai.interfaces import InferenceParams, ModelUnavailableError
from app.ai.pipeline import InspectionPipelineService
from config.settings import Settings

log = logging.getLogger(__name__)


def build_pipeline(s: Settings) -> tuple[InspectionPipelineService, list[str]]:
    warnings: list[str] = []

    def pick(real, mock, label):
        try:
            real.load_model()
            return real
        except ModelUnavailableError as exc:
            log.warning("%s: %s", label, exc)
            warnings.append(f"{label}: {exc}")
            return mock

    # Segmentation is disabled in the current app. To re-enable later:
    # seg = pick(YoloRailSegmentationService(s.seg_model_path), MockRailSegmentationService(), "Segmentation")
    seg = None
    det = pick(YoloDefectDetectionService(s.det_model_path), MockDefectDetectionService(), "Detection")
    params = InferenceParams(s.confidence, s.image_size, device=s.device)
    return InspectionPipelineService(seg, det, params, "original"), warnings
