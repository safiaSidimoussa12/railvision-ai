from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class AppState(QObject):
    """Shared UI state. Holds the pipeline (injected) and the results of the current session."""
    results_changed = Signal()

    def __init__(self, pipeline, settings, warnings: list[str] | None = None):
        super().__init__()
        self.pipeline, self.settings, self.warnings = pipeline, settings, warnings or []
        self.results: list = []

    def set_results(self, results: list) -> None:
        self.results = results
        self.results_changed.emit()

    def severity_for(self, defect_class: str) -> str | None:
        return self.settings.severity_map().get(defect_class)
