"""
System default envelopes (Phase 15): income without an envelope → Undistributed income;
expense without an envelope → General expenses.
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from models.finance import Envelope, Transaction, TransactionType

SYSTEM_UNDISTRIBUTED_INCOME = "undistributed_income"
SYSTEM_GENERAL_EXPENSES = "general_expenses"

DISPLAY_UNDISTRIBUTED_INCOME = "Undistributed income"
DISPLAY_GENERAL_EXPENSES = "General expenses"


def _get_or_create_system_envelope(session: Session, role: str, display_name: str) -> Envelope:
    row = session.scalar(select(Envelope).where(Envelope.system_role == role))
    if row is not None:
        return row
    env = Envelope(name=display_name, parent_id=None, system_role=role)
    session.add(env)
    session.flush()
    return env


def get_default_envelope_ids(session: Session) -> dict[str, int]:
    """
    Ensure the two system envelope rows exist; return ``{ role: id }``.
    Call on each transaction write path (cheap after first request).
    """
    inc = _get_or_create_system_envelope(
        session, SYSTEM_UNDISTRIBUTED_INCOME, DISPLAY_UNDISTRIBUTED_INCOME
    )
    exp = _get_or_create_system_envelope(
        session, SYSTEM_GENERAL_EXPENSES, DISPLAY_GENERAL_EXPENSES
    )
    return {
        SYSTEM_UNDISTRIBUTED_INCOME: inc.id,
        SYSTEM_GENERAL_EXPENSES: exp.id,
    }


def backfill_null_transaction_envelopes(session: Session) -> None:
    """Assign default envelopes to existing rows with ``envelope_id IS NULL``."""
    ids = get_default_envelope_ids(session)
    session.execute(
        update(Transaction)
        .where(Transaction.envelope_id.is_(None), Transaction.type == TransactionType.income)
        .values(envelope_id=ids[SYSTEM_UNDISTRIBUTED_INCOME])
    )
    session.execute(
        update(Transaction)
        .where(Transaction.envelope_id.is_(None), Transaction.type == TransactionType.expense)
        .values(envelope_id=ids[SYSTEM_GENERAL_EXPENSES])
    )


def resolve_transaction_envelope_id(
    session: Session, tx_type: TransactionType, envelope_id: int | None
) -> int | None:
    """Map ``None`` to the correct system envelope id for income/expense; transfers stay uncategorised."""
    if tx_type == TransactionType.transfer:
        return None
    if tx_type == TransactionType.envelope_transfer:
        return envelope_id
    if envelope_id is not None:
        return envelope_id
    ids = get_default_envelope_ids(session)
    if tx_type == TransactionType.income:
        return ids[SYSTEM_UNDISTRIBUTED_INCOME]
    return ids[SYSTEM_GENERAL_EXPENSES]


def is_system_envelope(envelope: Envelope) -> bool:
    return envelope.system_role is not None
