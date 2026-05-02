"""Envelope budget worksheet (Phase 15) and publish to recurrences + transactions."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models.finance import (
    Account,
    Envelope,
    EnvelopeBudgetExpense,
    EnvelopeBudgetIncome,
    Recurrence,
    RecurrenceFrequency,
    Setting,
    Transaction,
    TransactionType,
)
from schemas.budget_envelope import (
    EnvelopeBudgetExpenseLineIn,
    EnvelopeBudgetSheetOut,
    EnvelopeBudgetSheetPut,
    PublishExpenseIn,
    PublishIncomeIn,
)
from services.envelope_balance import validate_envelope_transfer

log = structlog.get_logger()
router = APIRouter(prefix="/envelope-budget", tags=["envelope-budget"])


def _base_currency(db: Session) -> str:
    row = db.query(Setting).first()
    return (row.base_currency if row else "EUR").upper()


@router.get("/sheet", response_model=EnvelopeBudgetSheetOut)
def get_sheet(db: Session = Depends(get_db)) -> EnvelopeBudgetSheetOut:
    incomes = (
        db.query(EnvelopeBudgetIncome)
        .order_by(EnvelopeBudgetIncome.sort_order, EnvelopeBudgetIncome.id)
        .all()
    )
    expenses = (
        db.query(EnvelopeBudgetExpense)
        .order_by(EnvelopeBudgetExpense.sort_order, EnvelopeBudgetExpense.id)
        .all()
    )
    return EnvelopeBudgetSheetOut(incomes=incomes, expenses=expenses)


def _validate_expense_lines(lines: list[EnvelopeBudgetExpenseLineIn]) -> None:
    for i, line in enumerate(lines):
        if line.parent_index is not None:
            if line.parent_index < 0 or line.parent_index >= i:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: parent_index must refer to an earlier row",
                )
            p = lines[line.parent_index]
            if p.amount_monthly is not None or p.envelope_id is not None:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: parent row may not have amount or envelope",
                )
        has_child = any(
            lines[j].parent_index == i for j in range(i + 1, len(lines))
        )
        #: Row with no budget line yet (new group / sub-group before envelope is chosen).
        is_unassigned = line.amount_monthly is None and line.envelope_id is None
        if has_child:
            if line.amount_monthly is not None or line.envelope_id is not None:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: parent rows must not set amount or envelope",
                )
            if line.one_time_transfer_amount is not None:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: parent rows must not set one_time_transfer_amount",
                )
        elif is_unassigned:
            if line.one_time_transfer_amount is not None:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: unassigned group rows must not set one_time_transfer_amount",
                )
        else:
            if line.amount_monthly is None or line.envelope_id is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: leaf rows require amount_monthly and envelope_id",
                )
            if (
                line.one_time_transfer_amount is not None
                and line.one_time_transfer_amount < 0
            ):
                raise HTTPException(
                    status_code=400,
                    detail=f"expense[{i}]: one_time_transfer_amount must be >= 0",
                )


@router.put("/sheet", response_model=EnvelopeBudgetSheetOut)
def put_sheet(data: EnvelopeBudgetSheetPut, db: Session = Depends(get_db)) -> EnvelopeBudgetSheetOut:
    _validate_expense_lines(data.expenses)

    incoming_income_ids = {x.id for x in data.incomes if x.id is not None}
    q_inc = db.query(EnvelopeBudgetIncome)
    if incoming_income_ids:
        q_inc = q_inc.filter(EnvelopeBudgetIncome.id.notin_(incoming_income_ids))
    for row in q_inc.all():
        db.delete(row)

    for line in data.incomes:
        if db.get(Envelope, line.envelope_id) is None:
            raise HTTPException(status_code=400, detail="Invalid envelope_id on income line")
        monthly = line.resolved_monthly_equivalent()
        if line.id is not None:
            existing = db.get(EnvelopeBudgetIncome, line.id)
            if existing is None:
                raise HTTPException(status_code=404, detail=f"Income line {line.id} not found")
            existing.name = line.name
            existing.planning_frequency = line.planning_frequency
            existing.amount_monthly = monthly
            existing.envelope_id = line.envelope_id
            existing.sort_order = line.sort_order
        else:
            db.add(
                EnvelopeBudgetIncome(
                    name=line.name,
                    planning_frequency=line.planning_frequency,
                    amount_monthly=monthly,
                    envelope_id=line.envelope_id,
                    sort_order=line.sort_order,
                )
            )

    old_by_id = {e.id: e for e in db.query(EnvelopeBudgetExpense).all()}
    for root in (
        db.query(EnvelopeBudgetExpense)
        .filter(EnvelopeBudgetExpense.parent_id.is_(None))
        .all()
    ):
        db.delete(root)
    db.flush()

    id_map: dict[int, int] = {}
    for i, line in enumerate(data.expenses):
        has_child = any(
            data.expenses[j].parent_index == i for j in range(i + 1, len(data.expenses))
        )
        parent_db = None
        if line.parent_index is not None:
            parent_db = id_map.get(line.parent_index)
            if parent_db is None:
                raise HTTPException(status_code=400, detail="Invalid parent_index chain")
        rec_id = None
        if line.id is not None and line.id in old_by_id:
            rec_id = old_by_id[line.id].recurrence_id
        ott = None if has_child else line.one_time_transfer_amount
        row = EnvelopeBudgetExpense(
            parent_id=parent_db,
            name=line.name,
            amount_monthly=line.amount_monthly,
            planning_frequency=line.planning_frequency,
            envelope_id=line.envelope_id,
            one_time_transfer_amount=ott,
            sort_order=line.sort_order,
            recurrence_id=rec_id,
        )
        db.add(row)
        db.flush()
        id_map[i] = row.id

    db.commit()
    return get_sheet(db)


@router.post("/incomes/{income_id}/publish", status_code=201)
def publish_income(
    income_id: int,
    body: PublishIncomeIn,
    db: Session = Depends(get_db),
) -> dict:
    inc = db.get(EnvelopeBudgetIncome, income_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Income line not found")
    acc = db.get(Account, body.account_id)
    if acc is None:
        raise HTTPException(status_code=404, detail="Account not found")

    if body.frequency != RecurrenceFrequency.monthly:
        raise HTTPException(status_code=400, detail="Only monthly frequency is supported for publish")
    if inc.planning_frequency != "monthly":
        raise HTTPException(
            status_code=400,
            detail="Publish income is only available when the line's planning frequency is monthly",
        )

    rec = Recurrence(
        frequency=body.frequency,
        next_due_date=body.next_due_date,
        end_date=body.end_date,
    )
    db.add(rec)
    db.flush()

    tx = Transaction(
        account_id=body.account_id,
        date=body.next_due_date,
        amount=inc.amount_monthly,
        currency=acc.currency.upper(),
        type=TransactionType.income,
        envelope_id=inc.envelope_id,
        recurrence_id=rec.id,
        notes=f"Budget: {inc.name}",
    )
    db.add(tx)
    inc.recurrence_id = rec.id
    inc.account_id = body.account_id
    db.commit()
    db.refresh(rec)
    db.refresh(tx)
    return {"recurrence_id": rec.id, "transaction_id": tx.id}


@router.post("/expenses/{expense_id}/publish", status_code=201)
def publish_expense(
    expense_id: int,
    body: PublishExpenseIn,
    db: Session = Depends(get_db),
) -> dict:
    exp = db.get(EnvelopeBudgetExpense, expense_id)
    if exp is None:
        raise HTTPException(status_code=404, detail="Expense line not found")
    if exp.amount_monthly is None or exp.envelope_id is None:
        raise HTTPException(status_code=400, detail="Only leaf expense lines can be published")
    if (
        db.query(EnvelopeBudgetExpense)
        .filter(EnvelopeBudgetExpense.parent_id == exp.id)
        .first()
        is not None
    ):
        raise HTTPException(status_code=400, detail="Only leaf expense lines can be published")

    try:
        validate_envelope_transfer(
            db,
            source_envelope_id=body.source_envelope_id,
            envelope_id=exp.envelope_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    cur = _base_currency(db)
    rec = Recurrence(
        frequency=RecurrenceFrequency.monthly,
        next_due_date=body.since_date,
        end_date=None,
    )
    db.add(rec)
    db.flush()

    tx = Transaction(
        account_id=None,
        date=body.since_date,
        amount=exp.amount_monthly,
        currency=cur,
        type=TransactionType.envelope_transfer,
        source_envelope_id=body.source_envelope_id,
        envelope_id=exp.envelope_id,
        recurrence_id=rec.id,
        notes=f"Budget: {exp.name}",
    )
    db.add(tx)
    exp.recurrence_id = rec.id
    db.commit()
    db.refresh(rec)
    db.refresh(tx)
    return {"recurrence_id": rec.id, "transaction_id": tx.id}
