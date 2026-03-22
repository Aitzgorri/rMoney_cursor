import datetime as dt

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Account, Transaction, TransactionType
from services.default_envelopes import resolve_transaction_envelope_id
from schemas.transactions import (
    TransactionCreate,
    TransactionListOut,
    TransactionOut,
    TransactionUpdate,
)

log = structlog.get_logger()
router = APIRouter(prefix="/transactions", tags=["transactions"])


def _get_or_404(transaction_id: int, db: Session) -> Transaction:
    tx = db.get(Transaction, transaction_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


@router.get("/", response_model=TransactionListOut)
async def list_transactions(
    account_id: int | None = None,
    type: TransactionType | None = None,
    category_id: int | None = None,
    envelope_id: int | None = None,
    payee_id: int | None = None,
    date_from: dt.date | None = Query(default=None),
    date_to: dt.date | None = Query(default=None),
    search: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> TransactionListOut:
    q = db.query(Transaction)

    if account_id is not None:
        q = q.filter(Transaction.account_id == account_id)
    if type is not None:
        q = q.filter(Transaction.type == type)
    if category_id is not None:
        q = q.filter(Transaction.category_id == category_id)
    if envelope_id is not None:
        q = q.filter(Transaction.envelope_id == envelope_id)
    if payee_id is not None:
        q = q.filter(Transaction.payee_id == payee_id)
    if date_from is not None:
        q = q.filter(Transaction.date >= date_from)
    if date_to is not None:
        q = q.filter(Transaction.date <= date_to)
    if search:
        q = q.filter(Transaction.notes.ilike(f"%{search}%"))

    total = q.count()
    items = q.order_by(Transaction.date.desc(), Transaction.id.desc()).offset(skip).limit(limit).all()

    return TransactionListOut(total=total, items=items)


@router.post("/", response_model=TransactionOut, status_code=201)
async def create_transaction(
    data: TransactionCreate, db: Session = Depends(get_db)
) -> Transaction:
    if db.get(Account, data.account_id) is None:
        raise HTTPException(status_code=404, detail="Account not found")

    payload = data.model_dump()
    payload["envelope_id"] = resolve_transaction_envelope_id(
        db, data.type, payload.get("envelope_id")
    )
    tx = Transaction(**payload)
    db.add(tx)
    db.commit()
    db.refresh(tx)
    log.info("transaction_created", id=tx.id, amount=str(tx.amount), type=tx.type)
    return tx


@router.get("/{transaction_id}", response_model=TransactionOut)
async def get_transaction(
    transaction_id: int, db: Session = Depends(get_db)
) -> Transaction:
    return _get_or_404(transaction_id, db)


@router.patch("/{transaction_id}", response_model=TransactionOut)
async def update_transaction(
    transaction_id: int, data: TransactionUpdate, db: Session = Depends(get_db)
) -> Transaction:
    tx = _get_or_404(transaction_id, db)
    updates = data.model_dump(exclude_unset=True)

    if "account_id" in updates and db.get(Account, updates["account_id"]) is None:
        raise HTTPException(status_code=404, detail="Account not found")

    for field, value in updates.items():
        setattr(tx, field, value)

    merged_type = updates.get("type", tx.type)
    if tx.envelope_id is None:
        tx.envelope_id = resolve_transaction_envelope_id(db, merged_type, None)

    db.commit()
    db.refresh(tx)
    return tx


@router.delete("/{transaction_id}", status_code=204)
async def delete_transaction(
    transaction_id: int, db: Session = Depends(get_db)
) -> None:
    tx = _get_or_404(transaction_id, db)
    db.delete(tx)
    db.commit()
    log.info("transaction_deleted", id=transaction_id)
