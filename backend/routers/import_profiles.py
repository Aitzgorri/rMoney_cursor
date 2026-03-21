"""Import profile CRUD — saved CSV column mapping configurations."""

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.import_profile import ImportProfile
from schemas.import_export import ImportProfileCreate, ImportProfileOut, ImportProfileUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/import-profiles", tags=["import-profiles"])


def _get_or_404(profile_id: int, db: Session) -> ImportProfile:
    profile = db.get(ImportProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Import profile not found")
    return profile


@router.get("/", response_model=list[ImportProfileOut])
async def list_import_profiles(db: Session = Depends(get_db)) -> list[ImportProfile]:
    return db.query(ImportProfile).order_by(ImportProfile.name).all()


@router.post("/", response_model=ImportProfileOut, status_code=201)
async def create_import_profile(
    data: ImportProfileCreate, db: Session = Depends(get_db)
) -> ImportProfile:
    profile = ImportProfile(**data.model_dump())
    db.add(profile)
    try:
        db.commit()
        db.refresh(profile)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An import profile with that name already exists")
    return profile


@router.get("/{profile_id}", response_model=ImportProfileOut)
async def get_import_profile(profile_id: int, db: Session = Depends(get_db)) -> ImportProfile:
    return _get_or_404(profile_id, db)


@router.patch("/{profile_id}", response_model=ImportProfileOut)
async def update_import_profile(
    profile_id: int, data: ImportProfileUpdate, db: Session = Depends(get_db)
) -> ImportProfile:
    profile = _get_or_404(profile_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    try:
        db.commit()
        db.refresh(profile)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An import profile with that name already exists")
    return profile


@router.delete("/{profile_id}", status_code=204)
async def delete_import_profile(profile_id: int, db: Session = Depends(get_db)) -> None:
    profile = _get_or_404(profile_id, db)
    db.delete(profile)
    db.commit()
