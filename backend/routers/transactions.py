import datetime as dt

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Account, Transaction, TransactionType
from services.default_envelopes import resolve_transaction_envelope_id
from services.envelope_balance import validate_envelope_transfer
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


def _validate_transfer_accounts(
    db: Session, account_id: int, counterparty_id: int, currency: str
) -> None:
    from_acc = db.get(Account, account_id)
    cp_acc = db.get(Account, counterparty_id)
    if from_acc is None or cp_acc is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if from_acc.currency != cp_acc.currency:
        raise HTTPException(
            status_code=400,
            detail="Transfer requires both accounts to use the same currency",
        )
    if from_acc.currency != currency:
        raise HTTPException(
            status_code=400,
            detail="Transaction currency must match both accounts",
        )


def _http_from_envelope_transfer_validation(exc: ValueError) -> HTTPException:
    msg = str(exc)
    status = 404 if msg == "Envelope not found" else 400
    return HTTPException(status_code=status, detail=msg)


def _validate_envelope_transfer_row(
    db: Session,
    *,
    source_envelope_id: int,
    envelope_id: int,
) -> None:
    try:
        validate_envelope_transfer(
            db,
            source_envelope_id=source_envelope_id,
            envelope_id=envelope_id,
        )
    except ValueError as e:
        raise _http_from_envelope_transfer_validation(e) from e


def _strip_envelope_transfer_aux(tx: Transaction) -> None:
    tx.category_id = None
    tx.payee_id = None
    tx.recurrence_id = None
    tx.counterparty_account_id = None


def _finalize_transaction_row(db: Session, tx: Transaction) -> None:
    """Normalize fields after PATCH setattr loop."""
    if tx.type == TransactionType.transfer:
        if tx.counterparty_account_id is None:
            raise HTTPException(
                status_code=400,
                detail="Transfer requires counterparty_account_id",
            )
        if tx.counterparty_account_id == tx.account_id:
            raise HTTPException(
                status_code=400,
                detail="transfer source and destination accounts must differ",
            )
        _validate_transfer_accounts(
            db, tx.account_id, tx.counterparty_account_id, tx.currency
        )
        tx.category_id = None
        tx.envelope_id = None
        tx.source_envelope_id = None
        tx.payee_id = None
        tx.recurrence_id = None
    elif tx.type == TransactionType.envelope_transfer:
        if tx.source_envelope_id is None or tx.envelope_id is None:
            raise HTTPException(
                status_code=400,
                detail="Envelope transfer requires source_envelope_id and envelope_id",
            )
        _strip_envelope_transfer_aux(tx)
        tx.account_id = None
        _validate_envelope_transfer_row(
            db,
            source_envelope_id=tx.source_envelope_id,
            envelope_id=tx.envelope_id,
        )
    else:
        tx.counterparty_account_id = None
        tx.source_envelope_id = None
        if tx.envelope_id is None:
            tx.envelope_id = resolve_transaction_envelope_id(db, tx.type, None)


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
        q = q.filter(
            or_(
                Transaction.account_id == account_id,
                Transaction.counterparty_account_id == account_id,
            )
        )
    if type is not None:
        q = q.filter(Transaction.type == type)
    if category_id is not None:
        q = q.filter(Transaction.category_id == category_id)
    if envelope_id is not None:
        q = q.filter(
            or_(
                Transaction.envelope_id == envelope_id,
                Transaction.source_envelope_id == envelope_id,
            )
        )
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
    if data.type == TransactionType.transfer:
        if data.account_id is None or db.get(Account, data.account_id) is None:
            raise HTTPException(status_code=404, detail="Account not found")
        _validate_transfer_accounts(
            db, data.account_id, data.counterparty_account_id, data.currency
        )
    elif data.type == TransactionType.envelope_transfer:
        assert data.source_envelope_id is not None and data.envelope_id is not None
        _validate_envelope_transfer_row(
            db,
            source_envelope_id=data.source_envelope_id,
            envelope_id=data.envelope_id,
        )
    else:
        if data.account_id is None or db.get(Account, data.account_id) is None:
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

    if "account_id" in updates:
        aid = updates["account_id"]
        if aid is not None and db.get(Account, aid) is None:
            raise HTTPException(status_code=404, detail="Account not found")

    if "counterparty_account_id" in updates:
        cp = updates["counterparty_account_id"]
        if cp is not None and db.get(Account, cp) is None:
            raise HTTPException(status_code=404, detail="Account not found")

    for field, value in updates.items():
        setattr(tx, field, value)

    _finalize_transaction_row(db, tx)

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
