"""Export endpoints — transactions as CSV or JSON."""

import datetime as dt

import structlog
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import or_

from database import get_db
from models.finance import Transaction, TransactionType
from schemas.transactions import TransactionOut
from services.import_export import transactions_to_csv, transactions_to_json

log = structlog.get_logger()
router = APIRouter(prefix="/export", tags=["export"])


def _query_transactions(
    db,
    account_id: int | None,
    type: TransactionType | None,
    category_id: int | None,
    envelope_id: int | None,
    date_from: dt.date | None,
    date_to: dt.date | None,
) -> list[Transaction]:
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
        q = q.filter(Transaction.envelope_id == envelope_id)
    if date_from is not None:
        q = q.filter(Transaction.date >= date_from)
    if date_to is not None:
        q = q.filter(Transaction.date <= date_to)
    return q.order_by(Transaction.date.desc(), Transaction.id.desc()).all()


@router.get("/transactions.csv")
async def export_transactions_csv(
    account_id: int | None = None,
    type: TransactionType | None = None,
    category_id: int | None = None,
    envelope_id: int | None = None,
    date_from: dt.date | None = Query(default=None),
    date_to: dt.date | None = Query(default=None),
    db=Depends(get_db),
) -> StreamingResponse:
    """Export transactions as a UTF-8 CSV file."""
    transactions = _query_transactions(db, account_id, type, category_id, envelope_id, date_from, date_to)
    csv_text = transactions_to_csv(transactions)
    filename = f"rmoney_transactions_{dt.date.today().isoformat()}.csv"
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/transactions.json", response_model=list[dict])
async def export_transactions_json(
    account_id: int | None = None,
    type: TransactionType | None = None,
    category_id: int | None = None,
    envelope_id: int | None = None,
    date_from: dt.date | None = Query(default=None),
    date_to: dt.date | None = Query(default=None),
    db=Depends(get_db),
) -> list[dict]:
    """Export transactions as a JSON array."""
    transactions = _query_transactions(db, account_id, type, category_id, envelope_id, date_from, date_to)
    return transactions_to_json(transactions)
