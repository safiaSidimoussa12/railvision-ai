import os
import time

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ai.implementations.mock import MockDefectDetectionService, MockRailSegmentationService  # noqa: E402
from app.ai.interfaces import Detection, DetectionResult, InspectionResult, SegmentationResult  # noqa: E402
from app.ai.pipeline import InspectionPipelineService  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.state import AppState  # noqa: E402
from config.settings import Settings  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    pipe = InspectionPipelineService(None, MockDefectDetectionService())
    w = MainWindow(AppState(pipe, Settings(), ["mock"]))
    yield w
    w.close()


def _img(p, w=80, h=60):
    Image.fromarray(np.full((h, w, 3), 90, np.uint8)).save(p); return str(p)


def test_inspection_flow_with_mock(window, qapp, tmp_path, monkeypatch):
    monkeypatch.setattr("app.ui.pages.new_inspection.QMessageBox.warning", lambda *a, **k: None)
    page = window.new_inspection_page
    bad = tmp_path / "x.txt"; bad.write_text("no")
    rejected = page.add_paths([_img(tmp_path / "a.png"), _img(tmp_path / "b.jpg"), str(bad)])
    assert len(rejected) == 1 and page.list.count() == 2
    page.start_inspection()
    for _ in range(200):
        qapp.processEvents(); time.sleep(0.02)
        if window.state.results:
            break
    assert len(window.state.results) == 2 and window.stack.currentIndex() == 1
    assert window.results_page.table.rowCount() == 0          # mock: no fake defects
    assert "not available" in window.results_page.status.text()


def test_results_viewer_selection_link(window, qapp, tmp_path):
    p = _img(tmp_path / "c.png", 200, 100)
    det = DetectionResult(True, [Detection(0, "crack", 0.9, (10, 10, 60, 40)),
                                 Detection(1, "wear", 0.4, (100, 20, 150, 80))], "original", "")
    window.state.set_results([InspectionResult(p, (200, 100), None, det)])
    rp = window.results_page
    assert rp.table.rowCount() == 2
    rp.table.selectRow(1)
    assert rp.viewer._boxes[1].pen().width() == 5 and rp.viewer._boxes[0].pen().width() == 2
    rp.conf_filter.setValue(0.5)
    assert rp.table.rowCount() == 1 and rp.table.item(0, 4).text() == "not configured"
    rp.view_mode.setCurrentText("Original")
    assert not rp.viewer._boxes[0].isVisible()


def test_history_page_without_database_is_disabled(window):
    hp = window.history_page
    assert not hp.table.isEnabled() and "unavailable" in hp.banner.text().lower()


def test_history_page_with_database(qapp, tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool
    from app.services.history_service import HistoryService
    from app.services.inspection_service import InspectionService
    from app.services.storage_service import StorageService
    from backend.database.models import Base
    from backend.database.session import init_session_factory
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine); sf = init_session_factory(engine)
    storage = StorageService(tmp_path / "st")
    isvc, hsvc = InspectionService(sf, storage), HistoryService(sf, storage)
    p = _img(tmp_path / "h.png")
    det = DetectionResult(True, [Detection(0, "crack", 0.9, (5, 5, 30, 30))], "original", "")
    isvc.persist([InspectionResult(p, (80, 60), None, det)])
    pipe = InspectionPipelineService(None, MockDefectDetectionService())
    w = MainWindow(AppState(pipe, Settings(), [], isvc, hsvc))
    assert w.history_page.table.rowCount() == 1 and w.history_page.table.item(0, 4).text() == "crack"
    w.history_page.table.selectRow(0); w.history_page._open()
    assert w.stack.currentIndex() == 1 and w.results_page.table.rowCount() == 1
    w.close()

