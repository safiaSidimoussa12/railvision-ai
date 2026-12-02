import threading
import numpy as np
import pytest
from PIL import Image

from app.ai.factory import build_pipeline
from app.ai.implementations.mock import MockDefectDetectionService, MockRailSegmentationService
from app.ai.implementations.yolo import YoloDefectDetectionService
from app.ai.interfaces import InferenceParams, ModelUnavailableError
from app.ai.pipeline import InspectionPipelineService
from app.utils.image_io import InvalidImageError, load_image_rgb
from config.settings import Settings


@pytest.fixture
def img(tmp_path):
    p = tmp_path / "a.png"
    Image.fromarray(np.zeros((40, 60, 3), np.uint8)).save(p)
    return p


@pytest.fixture
def pipe():
    return InspectionPipelineService(MockRailSegmentationService(), MockDefectDetectionService())


def test_load_valid_image(img):
    assert load_image_rgb(img).shape == (40, 60, 3)


def test_invalid_extension_and_corrupt(tmp_path):
    t = tmp_path / "x.txt"; t.write_text("hi")
    with pytest.raises(InvalidImageError): load_image_rgb(t)
    bad = tmp_path / "bad.png"; bad.write_bytes(b"not an image")
    with pytest.raises(InvalidImageError): load_image_rgb(bad)
    with pytest.raises(InvalidImageError): load_image_rgb(tmp_path / "missing.png")


def test_mock_services_make_no_predictions():
    im = np.zeros((10, 10, 3), np.uint8)
    s = MockRailSegmentationService().segment(im, InferenceParams())
    d = MockDefectDetectionService().detect(im, InferenceParams())
    assert not s.model_available and s.masks == []
    assert not d.model_available and d.detections == []


def test_pipeline_progress_and_result(pipe, img):
    events = []
    res = pipe.inspect(img, events.append)
    assert [e.stage for e in events] == ["loading", "segmentation", "detection", "done"]
    assert res.status == "completed" and res.image_size == (60, 40)
    assert res.detection.detections == []


def test_batch_with_invalid_image_continues(pipe, img, tmp_path):
    bad = tmp_path / "bad.png"; bad.write_bytes(b"x")
    res = pipe.process_batch([bad, img])
    assert [r.status for r in res] == ["failed", "completed"]
    assert pipe.combine_results(res)["failed"] == 1


def test_batch_cancel(pipe, img):
    ev = threading.Event(); ev.set()
    assert pipe.process_batch([img, img], cancel=ev) == []


def test_masked_without_mask_is_reported_not_silent(img):
    p = InspectionPipelineService(MockRailSegmentationService(), MockDefectDetectionService(),
                                  detection_input="masked")
    res = p.inspect(img)
    assert res.detection.input_mode == "original" and "no rail mask" in res.detection.message


def test_missing_model_file_raises(tmp_path):
    with pytest.raises(ModelUnavailableError):
        YoloDefectDetectionService(tmp_path / "nope.pt").load_model()


def test_factory_falls_back_to_mock_and_warns(tmp_path):
    s = Settings(seg_model_path=tmp_path / "a.pt", det_model_path=tmp_path / "b.pt")
    pipeline, warnings = build_pipeline(s)
    assert len(warnings) == 1 and "Detection" in warnings[0]
    assert pipeline.segmentation is None and not pipeline.detection.is_model_available()


def test_pipeline_without_segmentation_skips_stage(img):
    events = []
    p = InspectionPipelineService(None, MockDefectDetectionService())
    res = p.inspect(img, events.append)
    assert "segmentation" not in [e.stage for e in events] and res.segmentation is None
