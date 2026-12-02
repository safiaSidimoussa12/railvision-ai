from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QThread, Signal

log = logging.getLogger(__name__)


class InspectionWorker(QThread):
    progress = Signal(object)   # ProgressEvent
    completed = Signal(object)  # list[InspectionResult] (partial if cancelled)
    failed = Signal(str)

    def __init__(self, pipeline, paths, parent=None):
        super().__init__(parent)
        self._pipeline, self._paths = pipeline, list(paths)
        self._cancel = threading.Event()

    @property
    def was_cancelled(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        """Takes effect between images; an inference already running is not interrupted."""
        self._cancel.set()

    def run(self) -> None:
        try:
            self.completed.emit(self._pipeline.process_batch(self._paths, self.progress.emit, self._cancel))
        except Exception as exc:  # last-resort guard so the UI never dies with the thread
            log.exception("Inspection worker crashed")
            self.failed.emit(str(exc))
