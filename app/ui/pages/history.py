from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from app.services.history_service import HistoryQuery
from app.ui.state import AppState

_COLS = ["ID", "Image", "Date", "Defects", "Categories", "Status"]
_SORT_KEYS = ["id", "image", "date", "defects", None, "status"]  # categories is not sortable
_ALL = "All categories"


class HistoryPage(QWidget):
    open_requested = Signal(int)

    def __init__(self, state: AppState):
        super().__init__()
        self.setObjectName("page"); self.state = state
        self._q = HistoryQuery(); self._total = 0

        self.banner = QLabel(); self.banner.setObjectName("banner"); self.banner.setWordWrap(True)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search by image name or ID")
        self.search.returnPressed.connect(self._apply_filters)
        self.use_from = QCheckBox("From"); self.use_to = QCheckBox("To")
        self.d_from = QDateEdit(QDate.currentDate().addDays(-30)); self.d_to = QDateEdit(QDate.currentDate())
        for w in (self.d_from, self.d_to):
            w.setCalendarPopup(True); w.setDisplayFormat("yyyy-MM-dd")
        self.category = QComboBox(); self.category.addItem(_ALL)
        go = QPushButton("Apply"); go.clicked.connect(self._apply_filters)
        reset = QPushButton("Reset"); reset.clicked.connect(self._reset)
        frow = QHBoxLayout()
        for w in (self.search, self.use_from, self.d_from, self.use_to, self.d_to, self.category, go, reset):
            frow.addWidget(w)
        frow.setStretch(0, 1)

        self.table = QTableWidget(0, len(_COLS)); self.table.setHorizontalHeaderLabels(_COLS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide(); self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionsClickable(True)
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.horizontalHeader().sectionClicked.connect(self._on_header)
        self.table.horizontalHeader().setSortIndicator(2, Qt.SortOrder.DescendingOrder)
        self.table.setColumnWidth(0, 60); self.table.setColumnWidth(1, 260); self.table.setColumnWidth(2, 160)
        self.table.setColumnWidth(3, 80)
        self.table.itemDoubleClicked.connect(lambda *_: self._open())

        self.btn_open = QPushButton("Open results"); self.btn_open.setObjectName("primary")
        self.btn_open.clicked.connect(self._open)
        self.btn_delete = QPushButton("Delete"); self.btn_delete.clicked.connect(self._delete)
        self.btn_export = QPushButton("Export CSV"); self.btn_export.clicked.connect(self._export)
        self.btn_prev = QPushButton("‹ Prev"); self.btn_prev.clicked.connect(lambda: self._go(-1))
        self.btn_next = QPushButton("Next ›"); self.btn_next.clicked.connect(lambda: self._go(1))
        self.page_lbl = QLabel(""); self.page_lbl.setObjectName("muted")
        brow = QHBoxLayout()
        for w in (self.btn_open, self.btn_delete, self.btn_export):
            brow.addWidget(w)
        brow.addStretch(1)
        for w in (self.btn_prev, self.page_lbl, self.btn_next):
            brow.addWidget(w)

        root = QVBoxLayout(self); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(10)
        for item in (self.banner,):
            root.addWidget(item)
        root.addLayout(frow); root.addWidget(self.table, 1); root.addLayout(brow)

        state.history_changed.connect(self.refresh)
        self._enabled = state.history_service is not None
        if not self._enabled:
            self.banner.setText(f"History is unavailable: {state.db_error or 'no database'}. "
                                "Inspections still run but are not saved.")
            for w in (self.search, self.use_from, self.use_to, self.d_from, self.d_to, self.category, go, reset,
                      self.btn_open, self.btn_delete, self.btn_export, self.btn_prev, self.btn_next, self.table):
                w.setEnabled(False)
        else:
            self.banner.hide(); self.refresh()

    def showEvent(self, e):
        super().showEvent(e)
        if self._enabled:
            self.refresh()

    # ---- querying
    def _read_filters(self):
        q = self._q
        q.search = self.search.text()
        q.date_from = self.d_from.date().toPython() if self.use_from.isChecked() else None
        q.date_to = self.d_to.date().toPython() if self.use_to.isChecked() else None
        c = self.category.currentText(); q.category = None if c == _ALL else c

    def _apply_filters(self):
        self._read_filters(); self._q.page = 0; self.refresh()

    def _reset(self):
        self.search.clear(); self.use_from.setChecked(False); self.use_to.setChecked(False)
        self.category.setCurrentIndex(0); self._apply_filters()

    def _on_header(self, col: int):
        key = _SORT_KEYS[col]
        h = self.table.horizontalHeader()
        if key is None:
            h.setSortIndicator(_SORT_KEYS.index(self._q.sort_by), Qt.SortOrder.DescendingOrder
                               if self._q.descending else Qt.SortOrder.AscendingOrder)
            return
        self._q.descending = not self._q.descending if key == self._q.sort_by else (key in ("date", "id", "defects"))
        self._q.sort_by = key; self._q.page = 0
        h.setSortIndicator(col, Qt.SortOrder.DescendingOrder if self._q.descending else Qt.SortOrder.AscendingOrder)
        self.refresh()

    def _go(self, delta: int):
        self._q.page = max(0, self._q.page + delta); self.refresh()

    def refresh(self):
        if not self._enabled:
            return
        try:
            cats = self.state.history_service.categories()
            cur = self.category.currentText()
            self.category.blockSignals(True); self.category.clear(); self.category.addItem(_ALL)
            self.category.addItems(cats)
            self.category.setCurrentText(cur if cur in cats else _ALL); self.category.blockSignals(False)
            page = self.state.history_service.list(self._q)
            last = max(0, (page.total - 1) // self._q.page_size)
            if self._q.page > last:  # e.g. after deleting the last row of the last page
                self._q.page = last
                page = self.state.history_service.list(self._q)
        except Exception as exc:
            self.banner.setText(f"Cannot read history: {exc}"); self.banner.show(); return
        self.banner.hide(); self._total = page.total
        self.table.setRowCount(len(page.rows))
        for r, row in enumerate(page.rows):
            vals = [str(row.id), row.image_name, row.date.astimezone().strftime("%Y-%m-%d %H:%M"),
                    str(row.defect_count), ", ".join(row.categories) or "—", row.status]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v); it.setData(Qt.ItemDataRole.UserRole, row.id)
                self.table.setItem(r, c, it)
        self.page_lbl.setText(f"Page {self._q.page + 1} / {last + 1}  ·  {page.total} inspection(s)")
        self.btn_prev.setEnabled(self._q.page > 0); self.btn_next.setEnabled(self._q.page < last)

    # ---- actions
    def _selected_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        return self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None

    def _open(self):
        if (iid := self._selected_id()) is not None:
            self.open_requested.emit(iid)

    def _delete(self):
        iid = self._selected_id()
        if iid is None:
            return
        ans = QMessageBox.question(self, "Delete inspection",
                                   f"Delete inspection #{iid} and its stored images?\nThis cannot be undone.",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                   QMessageBox.StandardButton.Cancel)
        if ans == QMessageBox.StandardButton.Yes:
            try:
                self.state.history_service.delete(iid)
            except Exception as exc:
                QMessageBox.critical(self, "Delete failed", str(exc))
            self.refresh()

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export inspections", "inspections.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            self._read_filters()
            n = self.state.history_service.export_csv(self._q, path)
            QMessageBox.information(self, "Export", f"Exported {n} inspection(s) (current filters applied).")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))
