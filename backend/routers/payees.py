import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Payee
from schemas.payees import PayeeCreate, PayeeOut, PayeeUpdate

log = structlog.get_logger()
router = APIRouter(prefix="/payees", tags=["payees"])


def _get_or_404(payee_id: int, db: Session) -> Payee:
    payee = db.get(Payee, payee_id)
    if payee is None:
        raise HTTPException(status_code=404, detail="Payee not found")
    return payee


@router.get("/", response_model=list[PayeeOut])
async def list_payees(
    search: str | None = None,
    db: Session = Depends(get_db),
) -> list[Payee]:
    q = db.query(Payee)
    if search:
        q = q.filter(Payee.name.ilike(f"%{search}%"))
    return q.order_by(Payee.name).all()


@router.post("/", response_model=PayeeOut, status_code=201)
async def create_payee(data: PayeeCreate, db: Session = Depends(get_db)) -> Payee:
    payee = Payee(**data.model_dump())
    db.add(payee)
    try:
        db.commit()
        db.refresh(payee)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A payee with that name already exists")
    return payee


@router.get("/{payee_id}", response_model=PayeeOut)
async def get_payee(payee_id: int, db: Session = Depends(get_db)) -> Payee:
    return _get_or_404(payee_id, db)


@router.patch("/{payee_id}", response_model=PayeeOut)
async def update_payee(
    payee_id: int, data: PayeeUpdate, db: Session = Depends(get_db)
) -> Payee:
    payee = _get_or_404(payee_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(payee, field, value)
    try:
        db.commit()
        db.refresh(payee)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A payee with that name already exists")
    return payee


@router.delete("/{payee_id}", status_code=204)
async def delete_payee(payee_id: int, db: Session = Depends(get_db)) -> None:
    payee = _get_or_404(payee_id, db)
    db.delete(payee)
    db.commit()
