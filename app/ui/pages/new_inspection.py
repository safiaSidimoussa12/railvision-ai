from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QFrame, QScrollArea, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from app.ai.interfaces import InferenceParams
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

        # --- right: preview, params, progress
        self.preview = QLabel("Select an image to preview"); self.preview.setMinimumHeight(220)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.preview.setObjectName("card")
        self.info = QLabel(""); self.info.setObjectName("muted")

        self.conf = QDoubleSpinBox(); self.conf.setRange(0.01, 1.0); self.conf.setSingleStep(0.05)
        self.conf.setValue(state.settings.confidence)
        self.imgsz = QComboBox(); self.imgsz.addItems(["224", "320", "416", "640", "960", "1280"])
        self.imgsz.setCurrentText(str(state.settings.image_size))
        form = QFormLayout()
        form.addRow("Confidence threshold", self.conf)
        form.addRow("Image size", self.imgsz)
        params_box = QGroupBox("Inference parameters"); params_box.setLayout(form)

        self.banner = QLabel(); self.banner.setObjectName("banner"); self.banner.setWordWrap(True)
        self._refresh_banner()

        self.bar = QProgressBar(); self.bar.setValue(0)
        self.lbl_image = QLabel("Idle")
        self.lbl_det = QLabel("Detection: —")
        self.lbl_count = QLabel("Processed: 0 / 0")
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(90)
        self.log.setPlaceholderText("Errors and messages appear here")
        pbox = QGroupBox("Progress"); pl = QVBoxLayout(pbox)
        for w in (self.lbl_image, self.bar, self.lbl_det, self.lbl_count, self.log):
            pl.addWidget(w)

        self.btn_start = QPushButton("Start inspection"); self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self.start_inspection)
        self.btn_cancel = QPushButton("Cancel"); self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        brow = QHBoxLayout(); brow.addWidget(self.btn_start, 1); brow.addWidget(self.btn_cancel)

        # Scrollable content; Start/Cancel stay fixed below so they are always visible.
        content = QWidget(); content.setObjectName("page")
        cl = QVBoxLayout(content); cl.setContentsMargins(0, 0, 8, 0)
        for w in (self.banner, self.preview, self.info, params_box, pbox):
            cl.addWidget(w)
        cl.addStretch(1)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        right = QVBoxLayout(); right.addLayout(brow); right.addWidget(scroll, 1)  # buttons on top, always visible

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
        for b in (self.btn_add, self.btn_remove, self.btn_clear, self.conf, self.imgsz):
            b.setEnabled(not running)

    def _refresh_banner(self):
        if not self.state.pipeline.detection.is_model_available():
            self.banner.setText("Detection model not available. The app runs in mock mode and produces NO "
                                "predictions. Check Models/rails_defect_yolov11/weights/best.pt and the log.")
            self.banner.show()
        else:
            self.banner.hide()

    # ---- inspection
    def start_inspection(self):
        if not self._paths or (self._worker and self._worker.isRunning()):
            return
        pl = self.state.pipeline
        pl.params = InferenceParams(self.conf.value(), int(self.imgsz.currentText()), pl.params.iou, pl.params.device)
        self.log.clear(); self.bar.setMaximum(len(self._paths)); self.bar.setValue(0)
        self.lbl_count.setText(f"Processed: 0 / {len(self._paths)}")
        self._worker = InspectionWorker(pl, self._paths, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.start(); self._update_buttons()

    def _cancel(self):
        if self._worker:
            self._worker.cancel(); self.lbl_image.setText("Cancelling after the current image…")

    def _on_progress(self, e):
        total = e.total
        self.lbl_image.setText(f"{e.image}  ({e.index + 1}/{total})")
        det_mock = "" if self.state.pipeline.detection.is_model_available() else " (mock, no model)"
        if e.stage == "loading":
            self.lbl_det.setText("Detection: waiting")
        elif e.stage == "detection":
            self.lbl_det.setText("Detection: running" + det_mock)
        elif e.stage == "done":
            self.lbl_det.setText("Detection: done" + det_mock)
            self.bar.setValue(e.index + 1); self.lbl_count.setText(f"Processed: {e.index + 1} / {total}")
        elif e.stage == "failed":
            self.log.appendPlainText(f"[{e.image}] {e.message}")
            self.bar.setValue(e.index + 1); self.lbl_count.setText(f"Processed: {e.index + 1} / {total}")

    def _on_completed(self, results):
        cancelled = self._worker.was_cancelled
        self.lbl_image.setText("Cancelled" if cancelled else "Finished")
        self._update_buttons()
        if results:
            self.state.set_results(results)
            self.inspection_finished.emit()

    def _on_failed(self, msg):
        self.lbl_image.setText("Failed"); self.log.appendPlainText(f"Unexpected error: {msg}")
        self._update_buttons()
        QMessageBox.critical(self, "Inspection failed", msg)
