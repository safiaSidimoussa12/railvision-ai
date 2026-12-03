from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QThread, Signal

from app.services.inspection_service import PersistSummary

log = logging.getLogger(__name__)


class InspectionWorker(QThread):
    progress = Signal(object)   # ProgressEvent
    persisted = Signal(object)  # PersistSummary (emitted before `completed`)
    completed = Signal(object)  # list[InspectionResult] (partial if cancelled)
    failed = Signal(str)

    def __init__(self, pipeline, paths, persist=None, parent=None):
        super().__init__(parent)
        self._pipeline, self._paths, self._persist = pipeline, list(paths), persist
        self._cancel = threading.Event()

    @property
    def was_cancelled(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        """Takes effect between images; an inference already running is not interrupted."""
        self._cancel.set()

    def run(self) -> None:
        try:
            results = self._pipeline.process_batch(self._paths, self.progress.emit, self._cancel)
            if self._persist and results:
                try:
                    self.persisted.emit(self._persist(results))
                except Exception as exc:
                    log.exception("Saving results failed")
                    self.persisted.emit(PersistSummary(errors=[str(exc)]))
            self.completed.emit(results)
        except Exception as exc:  # last-resort guard so the UI never dies with the thread
            log.exception("Inspection worker crashed")
            self.failed.emit(str(exc))