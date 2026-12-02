from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from .types import DetectionResult, InferenceParams, SegmentationResult


class ModelUnavailableError(RuntimeError):
    """Model file missing, wrong task type, or failed to load."""


class RailSegmentationService(ABC):
    @abstractmethod
    def load_model(self) -> None: ...
    @abstractmethod
    def is_model_available(self) -> bool: ...
    @abstractmethod
    def segment(self, image: np.ndarray, params: InferenceParams) -> SegmentationResult: ...
    @abstractmethod
    def get_masks(self) -> list[np.ndarray]: ...
    @abstractmethod
    def release_resources(self) -> None: ...


class DefectDetectionService(ABC):
    @abstractmethod
    def load_model(self) -> None: ...
    @abstractmethod
    def is_model_available(self) -> bool: ...
    @abstractmethod
    def detect(self, image: np.ndarray, params: InferenceParams) -> DetectionResult: ...
    @abstractmethod
    def get_predictions(self) -> DetectionResult | None: ...
    @abstractmethod
    def release_resources(self) -> None: ...
