from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import sessionmaker

from app.services.storage_service import StorageService
from app.utils.image_io import load_image_rgb
from backend.database.models import Defect, Inspection

log = logging.getLogger(__name__)


@dataclass
class PersistSummary:
    saved: int = 0
    skipped: int = 0   # failed images, or runs without a loaded model (no predictions exist to save)
    errors: list[str] = field(default_factory=list)
    ids: list[int] = field(default_factory=list)


class InspectionService:
    def __init__(self, session_factory: sessionmaker, storage: StorageService,
                 severity_map: Callable[[], dict[str, str]] = dict):
        self._sf, self.storage, self._severity_map = session_factory, storage, severity_map

    def persist(self, results) -> PersistSummary:
        """Saves each completed result: DB rows + original copy + processed image with boxes.
        Severity comes only from the configured class->severity map, never from confidence."""
        out, sev = PersistSummary(), self._severity_map()
        for r in results:
            if r.error or not (r.detection and r.detection.model_available):
                out.skipped += 1
                continue
            written: list[str] = []
            try:
                dets = r.detection.detections
                with self._sf() as db:
                    insp = Inspection(image_path="", status="completed", total_defects=len(dets),
                                      model_available=True)
                    db.add(insp); db.flush()
                    stem = Path(r.image_path).stem
                    orig = self.storage.save_original(r.image_path, insp.id); written.append(orig)
                    proc = self.storage.save_processed(load_image_rgb(r.image_path), dets, insp.id, stem)
                    written.append(proc)
                    insp.image_path, insp.processed_image_path = orig, proc
                    for d in dets:
                        db.add(Defect(inspection_id=insp.id, defect_class=d.class_name,
                                      confidence=min(max(d.confidence, 0.0), 1.0),
                                      severity=sev.get(d.class_name), bbox_coordinates=list(d.bbox_xyxy)))
                    db.commit()
                    out.ids.append(insp.id)
            except Exception as exc:
                log.exception("Failed to save inspection for %s", r.image_path)
                self.storage.delete(*written)
                out.errors.append(f"{Path(r.image_path).name}: {exc}")
        out.saved = len(out.ids)
        return out
