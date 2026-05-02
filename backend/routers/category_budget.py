"""Category budget entries and period/year vs-actual report."""

import datetime
from decimal import Decimal

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
from models.finance import Category, CategoryBudgetEntry, CategoryType, Transaction, TransactionType
from schemas.budget_category import (
    CategoryBudgetEntryCreate,
    CategoryBudgetEntryOut,
    CategoryBudgetEntryUpdate,
    CategoryBudgetReportOut,
    CategoryBudgetReportRowOut,
)
from services.category_hierarchy import category_display_path
from services.planning_period import planning_period_bounds, planning_period_start_day_from_settings_row
from models.finance import Setting

log = structlog.get_logger()
router = APIRouter(prefix="/category-budget", tags=["category-budget"])


@router.get("/entries", response_model=list[CategoryBudgetEntryOut])
def list_entries(db: Session = Depends(get_db)) -> list[CategoryBudgetEntry]:
    return db.query(CategoryBudgetEntry).order_by(CategoryBudgetEntry.category_id).all()


@router.post("/entries", response_model=CategoryBudgetEntryOut, status_code=201)
def create_entry(
    data: CategoryBudgetEntryCreate, db: Session = Depends(get_db)
) -> CategoryBudgetEntry:
    if db.get(Category, data.category_id) is None:
        raise HTTPException(status_code=404, detail="Category not found")
    row = CategoryBudgetEntry(
        category_id=data.category_id,
        entry_kind=data.entry_kind,
        year_value=data.year_value,
        amount=data.amount,
    )
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Duplicate budget entry for category/kind/year")
    db.refresh(row)
    return row


@router.patch("/entries/{entry_id}", response_model=CategoryBudgetEntryOut)
def update_entry(
    entry_id: int, data: CategoryBudgetEntryUpdate, db: Session = Depends(get_db)
) -> CategoryBudgetEntry:
    row = db.get(CategoryBudgetEntry, entry_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    if data.amount is not None:
        row.amount = data.amount
    db.commit()
    db.refresh(row)
    return row


@router.delete("/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int, db: Session = Depends(get_db)) -> None:
    row = db.get(CategoryBudgetEntry, entry_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    db.delete(row)
    db.commit()


def _sum_tx_by_category(
    db: Session,
    *,
    date_from: datetime.date,
    date_to: datetime.date,
) -> dict[int, Decimal]:
    rows = (
        db.query(Transaction.category_id, func.sum(Transaction.amount))
        .filter(
            Transaction.category_id.isnot(None),
            Transaction.type.in_((TransactionType.income, TransactionType.expense)),
            Transaction.date >= date_from,
            Transaction.date <= date_to,
        )
        .group_by(Transaction.category_id)
        .all()
    )
    return {int(cid): Decimal(str(s or 0)) for cid, s in rows if cid is not None}


@router.get("/report", response_model=CategoryBudgetReportOut)
def report(
    view: str = Query(description="'period' or 'year'"),
    calendar_year: int | None = Query(default=None, ge=1900, le=9999),
    db: Session = Depends(get_db),
) -> CategoryBudgetReportOut:
    v = view.strip().lower()
    if v not in ("period", "year"):
        raise HTTPException(status_code=400, detail="view must be period or year")
    if v == "year" and calendar_year is None:
        raise HTTPException(status_code=400, detail="calendar_year required for year view")

    today = datetime.date.today()
    settings_row = db.query(Setting).first()
    start_dom = planning_period_start_day_from_settings_row(settings_row)

    if v == "period":
        period_start, period_end = planning_period_bounds(today, start_dom)
        date_from, date_to = period_start, period_end
        cal_y = None
    else:
        date_from = datetime.date(calendar_year, 1, 1)
        date_to = datetime.date(calendar_year, 12, 31)
        cal_y = calendar_year

    actual_by_cat = _sum_tx_by_category(db, date_from=date_from, date_to=date_to)

    q = db.query(CategoryBudgetEntry).join(Category)
    if v == "period":
        q = q.filter(CategoryBudgetEntry.entry_kind == "period")
    else:
        q = q.filter(
            CategoryBudgetEntry.entry_kind == "year",
            CategoryBudgetEntry.year_value == calendar_year,
        )
    entries = q.all()
    entry_by_cat = {e.category_id: e for e in entries}

    categories = db.query(Category).order_by(Category.type, Category.name).all()
    rows: list[CategoryBudgetReportRowOut] = []
    for c in categories:
        planned = Decimal("0")
        if c.id in entry_by_cat:
            planned = entry_by_cat[c.id].amount
        actual = actual_by_cat.get(c.id, Decimal("0"))
        # For expense categories, "actual" spending is positive in DB; plan is positive budget.
        rows.append(
            CategoryBudgetReportRowOut(
                category_id=c.id,
                category_name=category_display_path(db, c),
                category_type=c.type.value,
                planned=planned,
                actual=actual,
                variance=planned - actual,
            )
        )

    return CategoryBudgetReportOut(
        view=v,
        calendar_year=cal_y,
        period_start=str(date_from) if v == "period" else None,
        period_end=str(date_to) if v == "period" else None,
        rows=rows,
    )
