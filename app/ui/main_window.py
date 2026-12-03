from __future__ import annotations

from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from app.ui.pages.history import HistoryPage
from app.ui.pages.new_inspection import NewInspectionPage
from app.ui.pages.results import ResultsPage
from app.ui.state import AppState
from app.ui.styles.theme import build_qss


class MainWindow(QMainWindow):
    def __init__(self, state: AppState):
        super().__init__()
        self.state, self._dark = state, False
        self.setWindowTitle("RailVision AI")
        avail = QApplication.primaryScreen().availableGeometry()  # never taller/wider than the screen
        self.resize(min(1360, avail.width() - 40), min(820, avail.height() - 60))
        self.new_inspection_page = NewInspectionPage(state)
        self.results_page = ResultsPage(state)
        self.history_page = HistoryPage(state)
        self.history_page.open_requested.connect(self._open_from_history)
        self.new_inspection_page.inspection_finished.connect(lambda: self._go(1))

        self.stack = QStackedWidget()
        self._pages = [("New Inspection", self.new_inspection_page), ("Inspection Results", self.results_page),
                       ("Detection History", self.history_page)]
        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(210)
        sl = QVBoxLayout(side); sl.setContentsMargins(0, 0, 0, 0); sl.setSpacing(0)
        brand = QLabel("RailVision AI"); brand.setObjectName("brand"); sl.addWidget(brand)
        self._nav = []
        for i, (name, page) in enumerate(self._pages):
            b = QPushButton(name); b.setObjectName("nav"); b.setCheckable(True); b.setAutoExclusive(True)
            b.clicked.connect(lambda _=False, i=i: self._go(i)); sl.addWidget(b); self._nav.append(b)
            self.stack.addWidget(page)
        sl.addStretch(1)

        self.title = QLabel(); self.title.setObjectName("title")
        self.chip = QLabel(); self.chip.setObjectName("chip")
        self.theme_btn = QPushButton("Dark theme"); self.theme_btn.clicked.connect(self._toggle_theme)
        top = QFrame(); top.setObjectName("topbar"); top.setFixedHeight(52)
        tl = QHBoxLayout(top); tl.setContentsMargins(20, 0, 16, 0)
        tl.addWidget(self.title); tl.addStretch(1); tl.addWidget(self.chip); tl.addWidget(self.theme_btn)

        body = QVBoxLayout(); body.setSpacing(0); body.addWidget(top); body.addWidget(self.stack, 1)
        root = QWidget(); rl = QHBoxLayout(root); rl.setContentsMargins(0, 0, 0, 0); rl.setSpacing(0)
        rl.addWidget(side); rl.addLayout(body, 1); self.setCentralWidget(root)

        p = state.pipeline
        self.chip.setText("Detection model " + ("✓" if p.detection.is_model_available() else "✗ (not loaded)"))
        self.chip.setToolTip("\n".join(state.warnings) or "Model loaded")
        self._apply_theme(); self._go(0)

    def _open_from_history(self, inspection_id: int):
        try:
            result = self.state.history_service.get_result(inspection_id)
        except Exception as exc:
            QMessageBox.critical(self, "Cannot open inspection", str(exc)); return
        self.state.set_results([result]); self._go(1)

    def _go(self, i: int):
        self.stack.setCurrentIndex(i); self._nav[i].setChecked(True); self.title.setText(self._pages[i][0])

    def _toggle_theme(self):
        self._dark = not self._dark; self._apply_theme()

    def _apply_theme(self):
        QApplication.instance().setStyleSheet(build_qss(self._dark))
        self.theme_btn.setText("Light theme" if self._dark else "Dark theme")
