from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "maintenance", "inspector"]


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role = "inspector"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    role: str
    is_active: bool


class DefectIn(BaseModel):
    defect_class: str = Field(min_length=1, max_length=64)
    confidence: float = Field(ge=0, le=1)
    severity: str | None = None
    bbox_coordinates: list[float]
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("bbox_coordinates")
    @classmethod
    def _bbox(cls, v):
        if len(v) != 4 or v[2] <= v[0] or v[3] <= v[1]:
            raise ValueError("bbox must be [x1, y1, x2, y2] with x2>x1 and y2>y1")
        return v


class DefectOut(DefectIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    inspection_id: int
    detected_at: datetime


class InspectionCreate(BaseModel):
    image_path: str
    processed_image_path: str | None = None
    status: Literal["pending", "processing", "completed", "failed", "cancelled"] = "completed"
    model_available: bool = False
    defects: list[DefectIn] = []


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    image_path: str
    processed_image_path: str | None
    inspection_date: datetime
    status: str
    total_defects: int
    model_available: bool
    created_by: int | None
