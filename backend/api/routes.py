from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.deps import current_user, require_roles
from backend.core.security import create_token, hash_password, verify_password
from backend.database.models import Defect, Inspection, User
from backend.database.session import get_db
from backend.schemas.schemas import (DefectOut, InspectionCreate, InspectionOut, LoginRequest,
                                     TokenResponse, UserCreate, UserOut)

router = APIRouter()


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return TokenResponse(access_token=create_token(user.id, user.role))


@router.get("/users/me", response_model=UserOut, tags=["users"])
def me(user: User = Depends(current_user)):
    return user


@router.post("/users", response_model=UserOut, status_code=201, tags=["users"],
             dependencies=[Depends(require_roles("admin"))])
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    if db.scalar(select(User).where((User.username == body.username) | (User.email == body.email))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username or email already exists")
    user = User(username=body.username, email=body.email, role=body.role,
                password_hash=hash_password(body.password))
    db.add(user); db.commit(); db.refresh(user)
    return user


@router.post("/inspections", response_model=InspectionOut, status_code=201, tags=["inspections"])
def create_inspection(body: InspectionCreate, db: Session = Depends(get_db),
                      user: User = Depends(require_roles("admin", "inspector"))):
    insp = Inspection(image_path=body.image_path, processed_image_path=body.processed_image_path,
                      status=body.status, model_available=body.model_available,
                      total_defects=len(body.defects), created_by=user.id)
    insp.defects = [Defect(**d.model_dump()) for d in body.defects]
    db.add(insp); db.commit(); db.refresh(insp)
    return insp


@router.get("/inspections", response_model=list[InspectionOut], tags=["inspections"])
def list_inspections(skip: int = 0, limit: int = Query(50, le=200), db: Session = Depends(get_db),
                     _: User = Depends(current_user)):
    q = select(Inspection).order_by(Inspection.inspection_date.desc()).offset(skip).limit(limit)
    return db.scalars(q).all()


@router.get("/inspections/{inspection_id}/defects", response_model=list[DefectOut], tags=["defects"])
def inspection_defects(inspection_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if db.get(Inspection, inspection_id) is None:
        raise HTTPException(404, "Inspection not found")
    return db.scalars(select(Defect).where(Defect.inspection_id == inspection_id)).all()


@router.delete("/inspections/{inspection_id}", status_code=204, tags=["inspections"],
               dependencies=[Depends(require_roles("admin"))])
def delete_inspection(inspection_id: int, db: Session = Depends(get_db)):
    insp = db.get(Inspection, inspection_id)
    if insp is None:
        raise HTTPException(404, "Inspection not found")
    db.delete(insp); db.commit()


@router.get("/statistics/summary", tags=["statistics"])
def summary(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return {"inspections": db.scalar(select(func.count(Inspection.id))) or 0,
            "defects": db.scalar(select(func.count(Defect.id))) or 0}
