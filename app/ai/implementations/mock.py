"""Mock services: they never produce masks or detections.

They exist so the UI and pipeline can run before models are trained. Results carry
model_available=False so the UI can say so explicitly.
"""
from __future__ import annotations

import time

import numpy as np

from app.ai.interfaces import (DefectDetectionService, DetectionResult, InferenceParams,
                               RailSegmentationService, SegmentationResult)

_MSG = "AI model not available (mock service): no predictions were generated."


class MockRailSegmentationService(RailSegmentationService):
    def __init__(self, simulated_delay: float = 0.0):
        self._delay = simulated_delay
        self._last = SegmentationResult(False, [], _MSG)

    def load_model(self) -> None: pass
    def is_model_available(self) -> bool: return False

    def segment(self, image: np.ndarray, params: InferenceParams) -> SegmentationResult:
        time.sleep(self._delay)
        self._last = SegmentationResult(False, [], _MSG)
        return self._last

    def get_masks(self) -> list[np.ndarray]: return self._last.masks
    def release_resources(self) -> None: pass


class MockDefectDetectionService(DefectDetectionService):
    def __init__(self, simulated_delay: float = 0.0):
        self._delay = simulated_delay
        self._last: DetectionResult | None = None

    def load_model(self) -> None: pass
    def is_model_available(self) -> bool: return False

    def detect(self, image: np.ndarray, params: InferenceParams) -> DetectionResult:
        time.sleep(self._delay)
        self._last = DetectionResult(False, [], "original", _MSG)
        return self._last

    def get_predictions(self) -> DetectionResult | None: return self._last
    def release_resources(self) -> None: pass
