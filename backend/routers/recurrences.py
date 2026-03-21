import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Recurrence
from schemas.recurrences import RecurrenceCreate, RecurrenceOut, RecurrenceUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/recurrences", tags=["recurrences"])


def _get_or_404(recurrence_id: int, db: Session) -> Recurrence:
    recurrence = db.get(Recurrence, recurrence_id)
    if recurrence is None:
        raise HTTPException(status_code=404, detail="Recurrence not found")
    return recurrence


@router.get("/", response_model=list[RecurrenceOut])
async def list_recurrences(db: Session = Depends(get_db)) -> list[Recurrence]:
    return db.query(Recurrence).order_by(Recurrence.next_due_date).all()


@router.post("/", response_model=RecurrenceOut, status_code=201)
async def create_recurrence(
    data: RecurrenceCreate, db: Session = Depends(get_db)
) -> Recurrence:
    recurrence = Recurrence(**data.model_dump())
    db.add(recurrence)
    db.commit()
    db.refresh(recurrence)
    return recurrence


@router.get("/{recurrence_id}", response_model=RecurrenceOut)
async def get_recurrence(
    recurrence_id: int, db: Session = Depends(get_db)
) -> Recurrence:
    return _get_or_404(recurrence_id, db)


@router.patch("/{recurrence_id}", response_model=RecurrenceOut)
async def update_recurrence(
    recurrence_id: int, data: RecurrenceUpdate, db: Session = Depends(get_db)
) -> Recurrence:
    recurrence = _get_or_404(recurrence_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(recurrence, field, value)
    db.commit()
    db.refresh(recurrence)
    return recurrence


@router.delete("/{recurrence_id}", status_code=204)
async def delete_recurrence(
    recurrence_id: int, db: Session = Depends(get_db)
) -> None:
    recurrence = _get_or_404(recurrence_id, db)
    db.delete(recurrence)
    db.commit()
