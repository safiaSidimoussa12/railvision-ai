from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from app.ui.qt_utils import image_info, thumbnail_pixmap
from app.ui.state import AppState
from app.utils.image_io import ALLOWED_EXTENSIONS, InvalidImageError, validate_image_path
from app.workers.inspection_worker import InspectionWorker

_FILTER = "Images (" + " ".join(f"*{e}" for e in sorted(ALLOWED_EXTENSIONS)) + ")"


class NewInspectionPage(QWidget):
    inspection_finished = Signal()

    def __init__(self, state: AppState):
        super().__init__()
        self.setObjectName("page")
        self.state, self._worker = state, None
        self._paths: list[str] = []
        self._failures: list[str] = []
        self._summary = None

        # --- left: image selection
        self.list = QListWidget(); self.list.setIconSize(QSize(56, 56))
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.btn_add = QPushButton("Add images…"); self.btn_add.clicked.connect(self._browse)
        self.btn_remove = QPushButton("Remove selected"); self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear = QPushButton("Clear"); self.btn_clear.clicked.connect(self._clear)
        row = QHBoxLayout()
        for b in (self.btn_add, self.btn_remove, self.btn_clear):
            row.addWidget(b)
        left = QVBoxLayout(); left.addLayout(row); left.addWidget(self.list, 1)

        # --- right: actions, preview, one-line status
        self.btn_start = QPushButton("Start inspection"); self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self.start_inspection)
        self.btn_cancel = QPushButton("Cancel"); self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        brow = QHBoxLayout(); brow.addWidget(self.btn_start, 1); brow.addWidget(self.btn_cancel)

        self.banner = QLabel(); self.banner.setObjectName("banner"); self.banner.setWordWrap(True)
        self._refresh_banner()
        self.preview = QLabel("Select an image to preview"); self.preview.setMinimumHeight(260)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.preview.setObjectName("card")
        self.info = QLabel(""); self.info.setObjectName("muted")
        self.status = QLabel("Ready"); self.status.setWordWrap(True)

        right = QVBoxLayout(); right.addLayout(brow)
        for w in (self.banner, self.preview, self.info, self.status):
            right.addWidget(w)
        right.addStretch(1)

        root = QHBoxLayout(self); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(16)
        root.addLayout(left, 4); root.addLayout(right, 5)
        self._update_buttons()

    # ---- selection handling
    def _browse(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select railway images", "", _FILTER)
        if paths:
            self.add_paths(paths)

    def add_paths(self, paths: list[str]) -> list[str]:
        """Validates and adds paths. Returns the list of rejection messages."""
        rejected = []
        for p in paths:
            try:
                rp = str(validate_image_path(p))
            except InvalidImageError as exc:
                rejected.append(f"{Path(p).name}: {exc}"); continue
            if rp in self._paths:
                continue
            try:
                icon = QIcon(thumbnail_pixmap(rp, 56))
            except Exception:
                rejected.append(f"{Path(rp).name}: unreadable image"); continue
            self._paths.append(rp)
            item = QListWidgetItem(icon, Path(rp).name); item.setData(Qt.ItemDataRole.UserRole, rp)
            item.setToolTip(rp); self.list.addItem(item)
        if rejected:
            QMessageBox.warning(self, "Some files were skipped", "\n".join(rejected))
        self._update_buttons()
        return rejected

    def _remove_selected(self):
        for item in self.list.selectedItems():
            self._paths.remove(item.data(Qt.ItemDataRole.UserRole))
            self.list.takeItem(self.list.row(item))
        self._update_buttons()

    def _clear(self):
        self.list.clear(); self._paths.clear(); self.preview.setText("Select an image to preview")
        self.preview.setPixmap(QPixmap()); self.info.setText(""); self._update_buttons()

    def _on_current_changed(self, cur, _prev):
        if cur is None:
            return
        p = cur.data(Qt.ItemDataRole.UserRole)
        try:
            pm = thumbnail_pixmap(p, 700)
            self.preview.setPixmap(pm.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))
            i = image_info(p)
            self.info.setText(f"{Path(p).name} · {i['format']} · {i['width']}×{i['height']} px · "
                              f"{Path(p).stat().st_size / 1024:.0f} KB")
        except Exception as exc:
            self.info.setText(f"Cannot preview: {exc}")

    def _update_buttons(self):
        running = self._worker is not None and self._worker.isRunning()
        self.btn_start.setEnabled(bool(self._paths) and not running)
        self.btn_cancel.setEnabled(running)
        for b in (self.btn_add, self.btn_remove, self.btn_clear):
            b.setEnabled(not running)

    def _refresh_banner(self):
        if not self.state.pipeline.detection.is_model_available():
            self.banner.setText("Detection model not available. The app runs in mock mode and produces NO "
                                "predictions. Check Models/rails_defect_yolov11/weights/best.pt and the log.")
            self.banner.show()
        else:
            self.banner.hide()

    # ---- inspection (inference parameters come from settings / environment variables)
    def start_inspection(self):
        if not self._paths or (self._worker and self._worker.isRunning()):
            return
        self._failures = []
        self.status.setText(f"Starting… (0/{len(self._paths)})")
        self._summary = None
        persist = self.state.inspection_service.persist if self.state.inspection_service else None
        self._worker = InspectionWorker(self.state.pipeline, self._paths, persist, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.persisted.connect(lambda s: setattr(self, "_summary", s))
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.start(); self._update_buttons()

    def _cancel(self):
        if self._worker:
            self._worker.cancel(); self.status.setText("Cancelling after the current image…")

    def _on_progress(self, e):
        if e.stage == "failed":
            self._failures.append(f"{e.image}: {e.message}")
        elif e.stage != "done":
            self.status.setText(f"Processing {e.index + 1}/{e.total}: {e.image}")

    def _on_completed(self, results):
        n_fail = len(self._failures)
        label = "Cancelled" if self._worker.was_cancelled else "Finished"
        msg = f"{label}: {len(results) - n_fail} image(s) processed" + (f", {n_fail} failed" if n_fail else "")
        s = self._summary
        if self.state.inspection_service is None:
            msg += f". NOT saved: {self.state.db_error or 'database unavailable'}"
        elif s is not None:
            msg += f". Saved to history: {s.saved}"
            if not self.state.pipeline.detection.is_model_available():
                msg += " (nothing saved: detection model not loaded)"
        self.status.setText(msg)
        self._update_buttons()
        problems = self._failures + (s.errors if s else [])
        if problems:
            QMessageBox.warning(self, "Problems during inspection", "\n".join(problems))
        if s is not None and s.saved:
            self.state.history_changed.emit()
        if results:
            self.state.set_results(results)
            self.inspection_finished.emit()

    def _on_failed(self, msg):
        self.status.setText("Failed")
        self._update_buttons()
        QMessageBox.critical(self, "Inspection failed", msg)
