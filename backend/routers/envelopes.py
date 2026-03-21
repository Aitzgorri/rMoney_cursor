import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Envelope
from schemas.envelopes import EnvelopeCreate, EnvelopeOut, EnvelopeUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/envelopes", tags=["envelopes"])


def _get_or_404(envelope_id: int, db: Session) -> Envelope:
    envelope = db.get(Envelope, envelope_id)
    if envelope is None:
        raise HTTPException(status_code=404, detail="Envelope not found")
    return envelope


@router.get("/", response_model=list[EnvelopeOut])
async def list_envelopes(db: Session = Depends(get_db)) -> list[Envelope]:
    return db.query(Envelope).order_by(Envelope.name).all()


@router.post("/", response_model=EnvelopeOut, status_code=201)
async def create_envelope(
    data: EnvelopeCreate, db: Session = Depends(get_db)
) -> Envelope:
    envelope = Envelope(**data.model_dump())
    db.add(envelope)
    try:
        db.commit()
        db.refresh(envelope)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An envelope with that name already exists")
    return envelope


@router.get("/{envelope_id}", response_model=EnvelopeOut)
async def get_envelope(envelope_id: int, db: Session = Depends(get_db)) -> Envelope:
    return _get_or_404(envelope_id, db)


@router.patch("/{envelope_id}", response_model=EnvelopeOut)
async def update_envelope(
    envelope_id: int, data: EnvelopeUpdate, db: Session = Depends(get_db)
) -> Envelope:
    envelope = _get_or_404(envelope_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(envelope, field, value)
    try:
        db.commit()
        db.refresh(envelope)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An envelope with that name already exists")
    return envelope


@router.delete("/{envelope_id}", status_code=204)
async def delete_envelope(envelope_id: int, db: Session = Depends(get_db)) -> None:
    envelope = _get_or_404(envelope_id, db)
    db.delete(envelope)
    db.commit()
