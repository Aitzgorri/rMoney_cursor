"""
Period activity basis for envelope usage % (dashboard / vs-actual).

``percent_used`` = period expenses from the envelope ÷ (opening balance at period
start + credits during the period). Opening = ledger total for ``date < period_start``;
credits during the period = income to the envelope + envelope transfers **to** the
envelope, for ``period_start <= date <= period_end``.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from models.finance import Transaction, TransactionType


def _opening_balance_for_envelopes(
    session: Session,
    envelope_ids: list[int],
    period_start: dt.date,
) -> dict[int, Decimal]:
    """Per-envelope available balance from all transactions strictly before ``period_start``."""
    if not envelope_ids:
        return {}
    out: dict[int, Decimal] = {eid: Decimal(0) for eid in envelope_ids}
    before = period_start

    q_inc = (
        session.query(Transaction.envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.income,
            Transaction.envelope_id.in_(envelope_ids),
            Transaction.date < before,
        )
        .group_by(Transaction.envelope_id)
    )
    for eid, s in q_inc:
        out[int(eid)] += Decimal(str(s))

    q_to = (
        session.query(Transaction.envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.envelope_transfer,
            Transaction.envelope_id.in_(envelope_ids),
            Transaction.date < before,
        )
        .group_by(Transaction.envelope_id)
    )
    for eid, s in q_to:
        out[int(eid)] += Decimal(str(s))

    q_exp = (
        session.query(Transaction.envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.expense,
            Transaction.envelope_id.in_(envelope_ids),
            Transaction.date < before,
        )
        .group_by(Transaction.envelope_id)
    )
    for eid, s in q_exp:
        out[int(eid)] -= Decimal(str(s))

    q_from = (
        session.query(Transaction.source_envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.envelope_transfer,
            Transaction.source_envelope_id.in_(envelope_ids),
            Transaction.date < before,
        )
        .group_by(Transaction.source_envelope_id)
    )
    for eid, s in q_from:
        out[int(eid)] -= Decimal(str(s))

    return out


def _period_deposits_for_envelopes(
    session: Session,
    envelope_ids: list[int],
    period_start: dt.date,
    period_end: dt.date,
) -> dict[int, Decimal]:
    """Income + envelope transfers in, inclusive ``period_start``..``period_end``."""
    if not envelope_ids:
        return {}
    out: dict[int, Decimal] = {eid: Decimal(0) for eid in envelope_ids}

    q_inc = (
        session.query(Transaction.envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.income,
            Transaction.envelope_id.in_(envelope_ids),
            Transaction.date >= period_start,
            Transaction.date <= period_end,
        )
        .group_by(Transaction.envelope_id)
    )
    for eid, s in q_inc:
        out[int(eid)] += Decimal(str(s))

    q_to = (
        session.query(Transaction.envelope_id, func.sum(Transaction.amount))
        .filter(
            Transaction.type == TransactionType.envelope_transfer,
            Transaction.envelope_id.in_(envelope_ids),
            Transaction.date >= period_start,
            Transaction.date <= period_end,
        )
        .group_by(Transaction.envelope_id)
    )
    for eid, s in q_to:
        out[int(eid)] += Decimal(str(s))

    return out


def batch_usage_basis(
    session: Session,
    envelope_ids: list[int],
    period_start: dt.date,
    period_end: dt.date,
    spent_by_envelope: dict[int, Decimal],
) -> dict[int, tuple[Decimal, float]]:
    """
    For each id, ``(usage_basis, percent_used)``. ``spent_by_envelope`` may omit ids
    (treated as zero spent).
    """
    if not envelope_ids:
        return {}
    opening = _opening_balance_for_envelopes(session, envelope_ids, period_start)
    deposits = _period_deposits_for_envelopes(
        session, envelope_ids, period_start, period_end
    )
    out: dict[int, tuple[Decimal, float]] = {}
    for eid in envelope_ids:
        o = opening.get(eid, Decimal(0))
        d = deposits.get(eid, Decimal(0))
        basis = o + d
        spent = spent_by_envelope.get(eid, Decimal(0))
        if basis > 0:
            pct = round(float(spent / basis * 100), 1)
        else:
            pct = 100.0 if spent > 0 else 0.0
        out[eid] = (basis, pct)
    return out
