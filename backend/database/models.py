"""Detections (AI observations) and maintenance records (human interventions) are separate tables."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


ROLES = ("admin", "maintenance", "inspector")
MAINTENANCE_STATUSES = ("new", "pending", "assigned", "in_progress", "repaired", "closed")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="inspector")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint(f"role in {ROLES}", name="ck_user_role"),)


class AIModel(Base):
    __tablename__ = "ai_models"
    id: Mapped[int] = mapped_column(primary_key=True)
    model_name: Mapped[str] = mapped_column(String(128))
    model_type: Mapped[str] = mapped_column(String(20))  # segmentation | detection
    model_path: Mapped[str] = mapped_column(String(512))
    version: Mapped[str] = mapped_column(String(32), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (CheckConstraint("model_type in ('segmentation','detection')", name="ck_model_type"),)


class Inspection(Base):
    __tablename__ = "inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    image_path: Mapped[str] = mapped_column(String(512))
    processed_image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    inspection_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    total_defects: Mapped[int] = mapped_column(Integer, default=0)
    model_available: Mapped[bool] = mapped_column(Boolean, default=False)  # False => mock run
    segmentation_model_id: Mapped[int | None] = mapped_column(ForeignKey("ai_models.id"), nullable=True)
    detection_model_id: Mapped[int | None] = mapped_column(ForeignKey("ai_models.id"), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    defects: Mapped[list["Defect"]] = relationship(back_populates="inspection", cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("status in ('pending','processing','completed','failed','cancelled')",
                                      name="ck_inspection_status"),)


class Defect(Base):
    __tablename__ = "defects"
    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id", ondelete="CASCADE"), index=True)
    defect_class: Mapped[str] = mapped_column(String(64), index=True)
    confidence: Mapped[float] = mapped_column(Float)          # model confidence, NOT severity
    severity: Mapped[str | None] = mapped_column(String(20), nullable=True)  # from configured mapping only
    bbox_coordinates: Mapped[list] = mapped_column(JSON)      # [x1, y1, x2, y2] original-image pixels
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    inspection: Mapped[Inspection] = relationship(back_populates="defects")
    maintenance_records: Mapped[list["MaintenanceRecord"]] = relationship(
        back_populates="defect", cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("confidence >= 0 and confidence <= 1", name="ck_confidence_range"),)


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    defect_id: Mapped[int] = mapped_column(ForeignKey("defects.id", ondelete="CASCADE"), index=True)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    intervention_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    defect: Mapped[Defect] = relationship(back_populates="maintenance_records")
    __table_args__ = (CheckConstraint(f"status in {MAINTENANCE_STATUSES}", name="ck_maintenance_status"),)
