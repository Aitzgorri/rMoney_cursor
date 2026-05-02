from decimal import Decimal

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Account, Recurrence, Transaction, TransactionType
from schemas.recurrences import (
    RecurrenceCreate,
    RecurrenceOut,
    RecurrenceSampleTransactionOut,
    RecurrenceUpdate,
)
from services.default_envelopes import resolve_transaction_envelope_id

log = structlog.get_logger()
router = APIRouter(prefix="/recurrences", tags=["recurrences"])

_REC_TEMPLATE_NOTE = (
    "Recurring template — edit this transaction to set amount, category, payee, or transfers."
)


def _ensure_recurrence_template_transaction(db: Session, rec: Recurrence) -> None:
    """
    If no row links to this recurrence yet, add a zero-amount expense template
    on the first active account so list/detail can expose ``sample_transaction``.

    Skipped when there are no accounts (user must link a transaction manually).
    """
    linked = (
        db.query(Transaction.id)
        .filter(Transaction.recurrence_id == rec.id)
        .limit(1)
        .first()
    )
    if linked is not None:
        return
    acc = (
        db.query(Account)
        .filter(Account.is_active.is_(True))
        .order_by(Account.id)
        .first()
    )
    if acc is None:
        return
    env_id = resolve_transaction_envelope_id(db, TransactionType.expense, None)
    db.add(
        Transaction(
            account_id=acc.id,
            date=rec.next_due_date,
            amount=Decimal("0"),
            currency=acc.currency,
            type=TransactionType.expense,
            envelope_id=env_id,
            recurrence_id=rec.id,
            notes=_REC_TEMPLATE_NOTE,
        )
    )


def _tx_to_sample(tx: Transaction) -> RecurrenceSampleTransactionOut:
    return RecurrenceSampleTransactionOut(
        type=tx.type,
        amount=str(tx.amount),
        currency=tx.currency,
        notes=tx.notes,
        account_id=tx.account_id,
        category_id=tx.category_id,
        envelope_id=tx.envelope_id,
        source_envelope_id=tx.source_envelope_id,
        payee_id=tx.payee_id,
        counterparty_account_id=tx.counterparty_account_id,
    )


def _sample_for_recurrence(db: Session, recurrence_id: int) -> RecurrenceSampleTransactionOut | None:
    tx = (
        db.query(Transaction)
        .filter(Transaction.recurrence_id == recurrence_id)
        .order_by(Transaction.id.desc())
        .first()
    )
    return _tx_to_sample(tx) if tx is not None else None


def _recurrence_out(db: Session, rec: Recurrence) -> RecurrenceOut:
    base = RecurrenceOut.model_validate(rec)
    sample = _sample_for_recurrence(db, rec.id)
    return base.model_copy(update={"sample_transaction": sample})


def _get_or_404(recurrence_id: int, db: Session) -> Recurrence:
    recurrence = db.get(Recurrence, recurrence_id)
    if recurrence is None:
        raise HTTPException(status_code=404, detail="Recurrence not found")
    return recurrence


@router.get("/", response_model=list[RecurrenceOut])
async def list_recurrences(db: Session = Depends(get_db)) -> list[RecurrenceOut]:
    recs = db.query(Recurrence).order_by(Recurrence.next_due_date).all()
    if not recs:
        return []
    for r in recs:
        _ensure_recurrence_template_transaction(db, r)
    db.commit()
    rids = [r.id for r in recs]
    txs = (
        db.query(Transaction)
        .filter(Transaction.recurrence_id.in_(rids))
        .order_by(Transaction.recurrence_id, Transaction.id)
        .all()
    )
    latest_by_rid: dict[int, Transaction] = {}
    for t in txs:
        rid = t.recurrence_id
        if rid is None:
            continue
        cur = latest_by_rid.get(rid)
        if cur is None or t.id > cur.id:
            latest_by_rid[rid] = t
    out: list[RecurrenceOut] = []
    for r in recs:
        base = RecurrenceOut.model_validate(r)
        tx = latest_by_rid.get(r.id)
        sample = _tx_to_sample(tx) if tx is not None else None
        out.append(base.model_copy(update={"sample_transaction": sample}))
    return out


@router.post("/", response_model=RecurrenceOut, status_code=201)
async def create_recurrence(
    data: RecurrenceCreate, db: Session = Depends(get_db)
) -> RecurrenceOut:
    recurrence = Recurrence(**data.model_dump())
    db.add(recurrence)
    db.commit()
    db.refresh(recurrence)
    _ensure_recurrence_template_transaction(db, recurrence)
    db.commit()
    return _recurrence_out(db, recurrence)


@router.get("/{recurrence_id}", response_model=RecurrenceOut)
async def get_recurrence(
    recurrence_id: int, db: Session = Depends(get_db)
) -> RecurrenceOut:
    rec = _get_or_404(recurrence_id, db)
    _ensure_recurrence_template_transaction(db, rec)
    db.commit()
    return _recurrence_out(db, rec)


@router.patch("/{recurrence_id}", response_model=RecurrenceOut)
async def update_recurrence(
    recurrence_id: int, data: RecurrenceUpdate, db: Session = Depends(get_db)
) -> RecurrenceOut:
    recurrence = _get_or_404(recurrence_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(recurrence, field, value)
    db.commit()
    db.refresh(recurrence)
    _ensure_recurrence_template_transaction(db, recurrence)
    db.commit()
    return _recurrence_out(db, recurrence)


@router.delete("/{recurrence_id}", status_code=204)
async def delete_recurrence(
    recurrence_id: int, db: Session = Depends(get_db)
) -> None:
    recurrence = _get_or_404(recurrence_id, db)
    db.delete(recurrence)
    db.commit()
