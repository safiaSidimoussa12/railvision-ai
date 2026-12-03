from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from pathlib import Path

from sqlalchemy import and_, exists, func, select
from sqlalchemy.orm import sessionmaker

from app.ai.interfaces import Detection, DetectionResult, InspectionResult
from app.services.storage_service import StorageService
from backend.database.models import Defect, Inspection

_SORT = {"id": Inspection.id, "image": Inspection.image_path, "date": Inspection.inspection_date,
         "defects": Inspection.total_defects, "status": Inspection.status}


@dataclass
class HistoryQuery:
    search: str = ""
    date_from: date | None = None
    date_to: date | None = None
    category: str | None = None
    sort_by: str = "date"
    descending: bool = True
    page: int = 0
    page_size: int = 25


@dataclass
class HistoryRow:
    id: int
    image_name: str
    date: datetime
    defect_count: int
    categories: list[str] = field(default_factory=list)
    status: str = ""


@dataclass
class HistoryPage:
    rows: list[HistoryRow]
    total: int


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _day_bounds(d: date, end: bool) -> datetime:
    local = datetime.combine(d, time.max if end else time.min).astimezone()  # local day -> aware
    return local.astimezone(timezone.utc)


class HistoryService:
    def __init__(self, session_factory: sessionmaker, storage: StorageService):
        self._sf, self.storage = session_factory, storage

    @staticmethod
    def _where(q: HistoryQuery) -> list:
        conds = []
        if q.search.strip():
            s = q.search.strip()
            esc = s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = Inspection.image_path.ilike(f"%/%{esc}%", escape="\\")  # file name only, not the folder
            conds.append((like | (Inspection.id == int(s))) if s.isdigit() else like)
        if q.date_from:
            conds.append(Inspection.inspection_date >= _day_bounds(q.date_from, False))
        if q.date_to:
            conds.append(Inspection.inspection_date <= _day_bounds(q.date_to, True))
        if q.category:
            conds.append(exists().where(and_(Defect.inspection_id == Inspection.id,
                                             Defect.defect_class == q.category)))
        return conds

    def categories(self) -> list[str]:
        with self._sf() as db:
            return list(db.scalars(select(Defect.defect_class).distinct().order_by(Defect.defect_class)))

    def list(self, q: HistoryQuery) -> HistoryPage:
        col = _SORT.get(q.sort_by, Inspection.inspection_date)
        order = col.desc() if q.descending else col.asc()
        with self._sf() as db:
            where = self._where(q)
            total = db.scalar(select(func.count(Inspection.id)).where(*where)) or 0
            items = db.scalars(select(Inspection).where(*where).order_by(order, Inspection.id.desc())
                               .offset(q.page * q.page_size).limit(q.page_size)).all()
            return HistoryPage(self._rows(db, items), total)

    def _rows(self, db, items) -> list[HistoryRow]:
        cats: dict[int, set[str]] = {}
        if items:
            q = select(Defect.inspection_id, Defect.defect_class).where(
                Defect.inspection_id.in_([i.id for i in items])).distinct()
            for iid, c in db.execute(q):
                cats.setdefault(iid, set()).add(c)
        return [HistoryRow(i.id, re.sub(r"^\d+_", "", Path(i.image_path).name), _utc(i.inspection_date), i.total_defects,
                           sorted(cats.get(i.id, ())), i.status) for i in items]

    def get_result(self, inspection_id: int) -> InspectionResult:
        with self._sf() as db:
            insp = db.get(Inspection, inspection_id)
            if insp is None:
                raise LookupError(f"Inspection {inspection_id} not found")
            dets = [Detection(0, d.defect_class, d.confidence, tuple(d.bbox_coordinates))
                    for d in sorted(insp.defects, key=lambda d: d.id)]
            return InspectionResult(str(self.storage.absolute(insp.image_path)), None, None,
                                    DetectionResult(insp.model_available, dets, "original", ""))

    def delete(self, inspection_id: int) -> None:
        with self._sf() as db:
            insp = db.get(Inspection, inspection_id)
            if insp is None:
                return
            files = (insp.image_path, insp.processed_image_path)
            db.delete(insp); db.commit()
        self.storage.delete(*files)

    def export_csv(self, q: HistoryQuery, path: str | Path) -> int:
        """Exports every inspection matching the filters (ignores pagination). Returns row count."""
        n = 0
        with self._sf() as db, open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["inspection_id", "image", "date_utc", "defects", "categories", "status"])
            col = _SORT.get(q.sort_by, Inspection.inspection_date)
            stmt = select(Inspection).where(*self._where(q)).order_by(col.desc() if q.descending else col.asc())
            for chunk_start in range(0, 10**9, 500):
                items = db.scalars(stmt.offset(chunk_start).limit(500)).all()
                if not items:
                    break
                for r in self._rows(db, items):
                    w.writerow([r.id, r.image_name, r.date.strftime("%Y-%m-%d %H:%M:%S"), r.defect_count,
                                "; ".join(r.categories), r.status]); n += 1
        return n
