"""
Dashboard summary endpoint.

GET /dashboard/

Returns a single response containing all data needed to render the
dashboard: account balances, recent transactions (with joined names),
current-month envelope budget status, and upcoming recurrences.
"""

import datetime
from decimal import Decimal

import structlog
from fastapi import APIRouter, Depends
from sqlalchemy import and_, case, func, or_
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models.finance import (
    Account,
    Envelope,
    EnvelopeBudgetExpense,
    Recurrence,
    Setting,
    Transaction,
    TransactionType,
)
from schemas.dashboard import (
    AccountBalanceOut,
    DashboardOut,
    EnvelopeBudgetOut,
    RecentTransactionOut,
    UpcomingRecurrenceOut,
)
from services.category_hierarchy import category_display_path
from services.envelope_hierarchy import envelope_display_path
from services.envelope_period_usage import batch_usage_basis
from services.planning_period import (
    planning_period_bounds,
    planning_period_start_day_from_settings_row,
)

log = structlog.get_logger()
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    today = datetime.date.today()
    settings_row = db.query(Setting).first()
    start_dom = planning_period_start_day_from_settings_row(settings_row)
    period_start, period_end = planning_period_bounds(today, start_dom)

    # ── Account balances ─────────────────────────────────────────────────────
    balance_rows = (
        db.query(
            Account.id,
            Account.name,
            Account.currency,
            Account.account_type,
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                Transaction.type == TransactionType.income,
                                Transaction.account_id == Account.id,
                            ),
                            Transaction.amount,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("income"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                Transaction.type == TransactionType.expense,
                                Transaction.account_id == Account.id,
                            ),
                            Transaction.amount,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("expense"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                Transaction.type == TransactionType.transfer,
                                Transaction.counterparty_account_id == Account.id,
                            ),
                            Transaction.amount,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("transfer_in"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                Transaction.type == TransactionType.transfer,
                                Transaction.account_id == Account.id,
                            ),
                            Transaction.amount,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("transfer_out"),
        )
        .outerjoin(
            Transaction,
            or_(
                Transaction.account_id == Account.id,
                Transaction.counterparty_account_id == Account.id,
            ),
        )
        .filter(Account.is_active.is_(True))
        .group_by(Account.id)
        .order_by(Account.name)
        .all()
    )

    accounts = [
        AccountBalanceOut(
            id=row.id,
            name=row.name,
            currency=row.currency,
            account_type=row.account_type,
            balance=Decimal(str(row.income))
            - Decimal(str(row.expense))
            + Decimal(str(row.transfer_in))
            - Decimal(str(row.transfer_out)),
        )
        for row in balance_rows
    ]

    # ── Recent transactions (last 10, newest first) ───────────────────────────
    recent_txs = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.account),
            joinedload(Transaction.counterparty_account),
            joinedload(Transaction.category),
            joinedload(Transaction.envelope),
            joinedload(Transaction.source_envelope),
            joinedload(Transaction.payee),
        )
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(10)
        .all()
    )
    recent_transactions = [
        RecentTransactionOut(
            id=tx.id,
            date=tx.date,
            amount=tx.amount,
            currency=tx.currency,
            type=tx.type.value,
            notes=tx.notes,
            account_name=tx.account.name if tx.account else None,
            counterparty_account_name=tx.counterparty_account.name
            if tx.counterparty_account
            else None,
            category_name=category_display_path(db, tx.category)
            if tx.category
            else None,
            envelope_name=envelope_display_path(db, tx.envelope)
            if tx.envelope
            else None,
            source_envelope_name=envelope_display_path(db, tx.source_envelope)
            if tx.source_envelope
            else None,
            payee_name=tx.payee.name if tx.payee else None,
        )
        for tx in recent_txs
    ]

    # ── Envelope budgets (current planning period) ────────────────────────────
    # Planned: sum of monthly budget amounts from envelope worksheet leaf rows.
    plan_rows = (
        db.query(
            EnvelopeBudgetExpense.envelope_id,
            func.sum(EnvelopeBudgetExpense.amount_monthly).label("planned"),
        )
        .filter(
            EnvelopeBudgetExpense.envelope_id.isnot(None),
            EnvelopeBudgetExpense.amount_monthly.isnot(None),
        )
        .group_by(EnvelopeBudgetExpense.envelope_id)
        .all()
    )
    planned_by_envelope: dict[int, Decimal] = {
        row.envelope_id: Decimal(str(row.planned)) for row in plan_rows
    }

    # Actual: sum of expense transactions with an envelope tag in the period.
    spend_rows = (
        db.query(
            Transaction.envelope_id,
            func.sum(Transaction.amount).label("spent"),
        )
        .filter(
            Transaction.type == TransactionType.expense,
            Transaction.envelope_id.isnot(None),
            Transaction.date >= period_start,
            Transaction.date <= period_end,
        )
        .group_by(Transaction.envelope_id)
        .all()
    )
    spent_by_envelope: dict[int, Decimal] = {
        row.envelope_id: Decimal(str(row.spent)) for row in spend_rows
    }

    envelope_ids = sorted(set(planned_by_envelope) | set(spent_by_envelope))
    basis_pct = batch_usage_basis(
        db,
        envelope_ids,
        period_start,
        period_end,
        spent_by_envelope,
    )
    envelope_budgets: list[EnvelopeBudgetOut] = []
    for env_id in envelope_ids:
        envelope = db.get(Envelope, env_id)
        if envelope is None:
            continue
        planned = planned_by_envelope.get(env_id, Decimal(0))
        spent = spent_by_envelope.get(env_id, Decimal(0))
        basis, percent = basis_pct.get(env_id, (Decimal(0), 0.0))
        envelope_budgets.append(
            EnvelopeBudgetOut(
                envelope_id=env_id,
                envelope_name=envelope_display_path(db, envelope),
                planned=planned,
                spent=spent,
                usage_basis=basis,
                percent_used=percent,
            )
        )

    # ── Upcoming recurrences (due within 14 days) ─────────────────────────────
    horizon = today + datetime.timedelta(days=14)
    upcoming_rows = (
        db.query(Recurrence)
        .filter(
            Recurrence.next_due_date <= horizon,
            (Recurrence.end_date.is_(None)) | (Recurrence.end_date >= today),
        )
        .order_by(Recurrence.next_due_date)
        .limit(10)
        .all()
    )

    upcoming_recurrences: list[UpcomingRecurrenceOut] = []
    for rec in upcoming_rows:
        last_tx = (
            db.query(Transaction)
            .filter(Transaction.recurrence_id == rec.id)
            .order_by(Transaction.date.desc())
            .first()
        )
        upcoming_recurrences.append(
            UpcomingRecurrenceOut(
                id=rec.id,
                frequency=rec.frequency.value,
                next_due_date=rec.next_due_date,
                days_until_due=(rec.next_due_date - today).days,
                last_amount=last_tx.amount if last_tx else None,
                last_currency=last_tx.currency if last_tx else None,
                last_notes=last_tx.notes if last_tx else None,
                account_name=last_tx.account.name if last_tx and last_tx.account else None,
            )
        )

    log.debug(
        "dashboard_fetched",
        accounts=len(accounts),
        recent_txs=len(recent_transactions),
        budgets=len(envelope_budgets),
        upcoming=len(upcoming_recurrences),
    )
    return DashboardOut(
        as_of=today,
        planning_period_start=period_start,
        planning_period_end=period_end,
        accounts=accounts,
        recent_transactions=recent_transactions,
        envelope_budgets=envelope_budgets,
        upcoming_recurrences=upcoming_recurrences,
    )
