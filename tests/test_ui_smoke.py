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
