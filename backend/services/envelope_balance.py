"""
Per-envelope **available** balance from transaction history (Phase 15 — envelope crediting).

Available = income credited to the envelope + ``envelope_transfer`` **to** the envelope
− expenses from the envelope − ``envelope_transfer`` **from** the envelope.

Does not change bank account balances. Used for **display** (`GET /envelopes/`) and expense hints; envelope transfers are allowed even when the source would go **negative**.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from models.finance import Account, Envelope, Transaction, TransactionType


def _apply_exclude(q, exclude_transaction_id: int | None):
    if exclude_transaction_id is not None:
        q = q.filter(Transaction.id != exclude_transaction_id)
    return q


def envelope_available_balance(
    session: Session,
    envelope_id: int,
    *,
    exclude_transaction_id: int | None = None,
) -> Decimal:
    """Sum ledger entries affecting ``envelope_id``, optionally excluding one row (e.g. PATCH)."""
    all_bal = envelope_available_balances(
        session, exclude_transaction_id=exclude_transaction_id
    )
    return all_bal.get(envelope_id, Decimal(0))


def envelope_available_balances(
    session: Session,
    *,
    exclude_transaction_id: int | None = None,
) -> dict[int, Decimal]:
    """
    Map every envelope id to available balance (zeros omitted from inner loops;
    all envelopes from ``envelopes`` table included in the result).
    """
    balances: dict[int, Decimal] = defaultdict(lambda: Decimal(0))

    def add_income():
        q = session.query(Transaction.envelope_id, func.sum(Transaction.amount)).filter(
            Transaction.type == TransactionType.income,
            Transaction.envelope_id.isnot(None),
        )
        q = _apply_exclude(q, exclude_transaction_id).group_by(Transaction.envelope_id)
        for eid, s in q:
            balances[int(eid)] += Decimal(str(s))

    def add_transfer_to():
        q = session.query(Transaction.envelope_id, func.sum(Transaction.amount)).filter(
            Transaction.type == TransactionType.envelope_transfer,
            Transaction.envelope_id.isnot(None),
        )
        q = _apply_exclude(q, exclude_transaction_id).group_by(Transaction.envelope_id)
        for eid, s in q:
            balances[int(eid)] += Decimal(str(s))

    def sub_expense():
        q = session.query(Transaction.envelope_id, func.sum(Transaction.amount)).filter(
            Transaction.type == TransactionType.expense,
            Transaction.envelope_id.isnot(None),
        )
        q = _apply_exclude(q, exclude_transaction_id).group_by(Transaction.envelope_id)
        for eid, s in q:
            balances[int(eid)] -= Decimal(str(s))

    def sub_transfer_from():
        q = session.query(
            Transaction.source_envelope_id, func.sum(Transaction.amount)
        ).filter(
            Transaction.type == TransactionType.envelope_transfer,
            Transaction.source_envelope_id.isnot(None),
        )
        q = _apply_exclude(q, exclude_transaction_id).group_by(
            Transaction.source_envelope_id
        )
        for eid, s in q:
            balances[int(eid)] -= Decimal(str(s))

    add_income()
    add_transfer_to()
    sub_expense()
    sub_transfer_from()

    out: dict[int, Decimal] = {}
    for row in session.query(Envelope.id):
        eid = int(row[0])
        out[eid] = balances.get(eid, Decimal(0))
    return out


def validate_envelope_transfer(
    session: Session,
    *,
    account_id: int,
    source_envelope_id: int,
    envelope_id: int,
) -> None:
    """
    Ensure account and envelopes exist and source ≠ destination.

    Envelope **available** balances may go negative; this does not check funds.

    Raises ``ValueError`` with a user-facing message (map to HTTP 400 / 404 in routers).
    """
    if session.get(Account, account_id) is None:
        raise ValueError("Account not found")
    src_env = session.get(Envelope, source_envelope_id)
    dst_env = session.get(Envelope, envelope_id)
    if src_env is None or dst_env is None:
        raise ValueError("Envelope not found")
    if source_envelope_id == envelope_id:
        raise ValueError("Envelope transfer source and destination must differ")
