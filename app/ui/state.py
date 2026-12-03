from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class AppState(QObject):
    """Shared UI state: pipeline, settings, services (None when the database is unavailable) and
    the results currently shown in the Results page."""
    results_changed = Signal()
    history_changed = Signal()

    def __init__(self, pipeline, settings, warnings: list[str] | None = None,
                 inspection_service=None, history_service=None, db_error: str | None = None):
        super().__init__()
        self.pipeline, self.settings, self.warnings = pipeline, settings, warnings or []
        self.inspection_service, self.history_service, self.db_error = inspection_service, history_service, db_error
        self.results: list = []

    def set_results(self, results: list) -> None:
        self.results = results
        self.results_changed.emit()

    def severity_for(self, defect_class: str) -> str | None:
        return self.settings.severity_map().get(defect_class)
