from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QGraphicsPixmapItem,
                               QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from app.ui.qt_utils import rgb_to_qimage, thumbnail_pixmap
from app.ui.state import AppState
from app.utils.image_io import InvalidImageError, load_image_rgb

_PALETTE = ["#FF5252", "#FFB300", "#00E676", "#40C4FF", "#E040FB", "#FF6E40", "#B2FF59", "#18FFFF"]


def _color(class_id: int) -> QColor:
    return QColor(_PALETTE[class_id % len(_PALETTE)])


class ImageViewer(QGraphicsView):
    defect_clicked = Signal(int)

    def __init__(self):
        super().__init__()
        self._scene = QGraphicsScene(self); self.setScene(self._scene)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self._mask_item = None; self._boxes: dict[int, QGraphicsRectItem] = {}
        self._press = QPointF(); self._has_image = False

    def clear_image(self):
        self._scene.clear(); self._mask_item = None; self._boxes = {}; self._has_image = False

    def set_image(self, qimage, mask_qimage=None):
        self.clear_image()
        self._scene.addItem(QGraphicsPixmapItem(QPixmap.fromImage(qimage)))
        if mask_qimage is not None:
            self._mask_item = QGraphicsPixmapItem(QPixmap.fromImage(mask_qimage)); self._mask_item.setZValue(1)
            self._scene.addItem(self._mask_item)
        self._scene.setSceneRect(0, 0, qimage.width(), qimage.height()); self._has_image = True
        self.fit()

    def set_detections(self, items: list[tuple[int, object]]):
        for it in self._boxes.values():
            self._scene.removeItem(it)
        self._boxes = {}
        for idx, d in items:
            x1, y1, x2, y2 = d.bbox_xyxy
            r = QGraphicsRectItem(x1, y1, x2 - x1, y2 - y1)
            pen = QPen(_color(d.class_id), 2); pen.setCosmetic(True); r.setPen(pen)
            r.setData(0, idx); r.setZValue(2)
            lbl = QGraphicsSimpleTextItem(f"{d.class_name} {d.confidence:.2f}", r)
            lbl.setBrush(QBrush(_color(d.class_id)))
            lbl.setFlag(QGraphicsSimpleTextItem.GraphicsItemFlag.ItemIgnoresTransformations)
            lbl.setPos(x1, y1)
            self._scene.addItem(r); self._boxes[idx] = r

    def set_overlays(self, seg: bool, det: bool):
        if self._mask_item:
            self._mask_item.setVisible(seg)
        for b in self._boxes.values():
            b.setVisible(det)

    def highlight(self, idx: int | None):
        for i, b in self._boxes.items():
            pen = b.pen(); pen.setWidth(5 if i == idx else 2); b.setPen(pen)
            b.setBrush(QBrush(QColor(255, 255, 0, 50)) if i == idx else QBrush(Qt.BrushStyle.NoBrush))
            b.setZValue(3 if i == idx else 2)

    def fit(self):
        if self._has_image:
            self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, e):
        self.scale(*(2 * [1.15 ** (e.angleDelta().y() / 120)]))

    def mousePressEvent(self, e):
        self._press = e.position(); super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if (e.position() - self._press).manhattanLength() < 4:  # a click, not a pan
            for it in self.items(e.position().toPoint()):
                if isinstance(it, QGraphicsRectItem) and it.data(0) is not None and it.isVisible():
                    self.defect_clicked.emit(int(it.data(0))); break


class ResultsPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.setObjectName("page"); self.state = state
        self._cur = None  # current InspectionResult

        self.images = QListWidget(); self.images.setIconSize(QSize(48, 48)); self.images.setMaximumWidth(230)
        self.images.currentRowChanged.connect(self._load_row)

        self.viewer = ImageViewer(); self.viewer.defect_clicked.connect(self._select_defect)
        self.view_mode = QComboBox(); self.view_mode.addItems(["Processed", "Original"])
        self.cb_det = QCheckBox("Detections"); self.cb_det.setChecked(True)
        self.cb_det.toggled.connect(self._apply_overlays)
        self.view_mode.currentIndexChanged.connect(self._apply_overlays)
        from PySide6.QtWidgets import QPushButton
        fit = QPushButton("Fit"); fit.clicked.connect(self.viewer.fit)
        tb = QHBoxLayout()
        for w in (QLabel("View:"), self.view_mode, self.cb_det, fit):
            tb.addWidget(w)
        tb.addStretch(1)
        center = QVBoxLayout(); center.addLayout(tb); center.addWidget(self.viewer, 1)

        self.status = QLabel(""); self.status.setWordWrap(True); self.status.setObjectName("banner")
        self.cls_filter = QComboBox(); self.cls_filter.currentIndexChanged.connect(self._refresh_defects)
        self.conf_filter = QDoubleSpinBox(); self.conf_filter.setRange(0, 1); self.conf_filter.setSingleStep(0.05)
        self.conf_filter.valueChanged.connect(self._refresh_defects)
        frow = QHBoxLayout()
        for w in (QLabel("Class"), self.cls_filter, QLabel("Min conf"), self.conf_filter):
            frow.addWidget(w)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["#", "Class", "Confidence", "BBox (x1,y1,x2,y2)", "Severity"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide(); self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._on_table_selection)
        right = QVBoxLayout(); right.addWidget(self.status); right.addLayout(frow); right.addWidget(self.table, 1)
        rw = QWidget(); rw.setLayout(right); rw.setMinimumWidth(380); rw.setMaximumWidth(520)

        root = QHBoxLayout(self); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(12)
        root.addWidget(self.images); root.addLayout(center, 1); root.addWidget(rw)
        state.results_changed.connect(self.reload)
        self.status.setText("No results yet. Run an inspection first.")

    def reload(self):
        self.images.blockSignals(True); self.images.clear()
        for r in self.state.results:
            name = Path(r.image_path).name
            n = len(r.detection.detections) if r.detection else 0
            try:
                icon = QIcon(thumbnail_pixmap(r.image_path, 48))
            except Exception:
                icon = QIcon()
            label = f"{name}\n" + ("FAILED" if r.error else f"{n} detection(s)")
            self.images.addItem(QListWidgetItem(icon, label))
        self.images.blockSignals(False)
        if self.state.results:
            self.images.setCurrentRow(0); self._load_row(0)

    def _load_row(self, row: int):
        if not (0 <= row < len(self.state.results)):
            return
        self._cur = r = self.state.results[row]
        self.viewer.clear_image(); self.table.setRowCount(0)
        if r.error:
            self.status.setText(f"Inspection failed: {r.error}"); return
        try:
            img = load_image_rgb(r.image_path)
        except InvalidImageError as exc:
            self.status.setText(f"Cannot load image: {exc}"); return
        self.viewer.set_image(rgb_to_qimage(img))
        ok = bool(r.detection and r.detection.model_available)
        self.status.setText("OK" if ok else (r.detection.message if r.detection else "No detection result"))
        self.status.setVisible(not ok)
        classes = sorted({d.class_name for d in r.detection.detections}) if r.detection else []
        self.cls_filter.blockSignals(True); self.cls_filter.clear(); self.cls_filter.addItem("All classes")
        self.cls_filter.addItems(classes); self.cls_filter.blockSignals(False)
        self._refresh_defects()

    def _filtered(self):
        if not (self._cur and self._cur.detection):
            return []
        cls = self.cls_filter.currentText()
        return [(i, d) for i, d in enumerate(self._cur.detection.detections)
                if (cls == "All classes" or d.class_name == cls) and d.confidence >= self.conf_filter.value()]

    def _refresh_defects(self):
        items = self._filtered()
        self.table.blockSignals(True); self.table.setRowCount(len(items))
        for row, (idx, d) in enumerate(items):
            sev = self.state.severity_for(d.class_name) or "not configured"
            vals = [str(idx + 1), d.class_name, f"{d.confidence:.3f}",
                    ", ".join(f"{v:.0f}" for v in d.bbox_xyxy), sev]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v); it.setData(Qt.ItemDataRole.UserRole, idx); self.table.setItem(row, c, it)
        self.table.blockSignals(False)
        self.viewer.set_detections(items); self._apply_overlays(); self.viewer.highlight(None)

    def _apply_overlays(self, *_):
        processed = self.view_mode.currentText() == "Processed"
        self.cb_det.setEnabled(processed)
        self.viewer.set_overlays(False, processed and self.cb_det.isChecked())

    def _on_table_selection(self):
        rows = self.table.selectionModel().selectedRows()
        self.viewer.highlight(self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None)

    def _select_defect(self, idx: int):
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) == idx:
                self.table.selectRow(row); return
