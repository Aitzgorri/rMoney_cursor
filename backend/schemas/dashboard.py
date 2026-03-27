"""Pydantic schemas for the GET /dashboard/ endpoint."""

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel


class AccountBalanceOut(BaseModel):
    id: int
    name: str
    currency: str
    account_type: str
    balance: Decimal


class RecentTransactionOut(BaseModel):
    id: int
    date: dt.date
    amount: Decimal
    currency: str
    type: str
    notes: str | None
    #: Null when ``type`` is ``envelope_transfer`` (no bank account on the row).
    account_name: str | None
    #: Set when ``type`` is ``transfer`` (destination account name).
    counterparty_account_name: str | None = None
    category_name: str | None
    envelope_name: str | None
    #: Set when ``type`` is ``envelope_transfer`` (source envelope display path).
    source_envelope_name: str | None = None
    payee_name: str | None


class EnvelopeBudgetOut(BaseModel):
    envelope_id: int
    envelope_name: str
    planned: Decimal
    spent: Decimal
    #: Opening balance at period start + income and envelope transfers in during the period.
    usage_basis: Decimal
    percent_used: float


class UpcomingRecurrenceOut(BaseModel):
    id: int
    frequency: str
    next_due_date: dt.date
    days_until_due: int
    last_amount: Decimal | None
    last_currency: str | None
    last_notes: str | None
    account_name: str | None


class DashboardOut(BaseModel):
    as_of: dt.date
    #: Inclusive bounds for envelope budget / vs-actual reporting.
    planning_period_start: dt.date
    planning_period_end: dt.date
    accounts: list[AccountBalanceOut]
    recent_transactions: list[RecentTransactionOut]
    envelope_budgets: list[EnvelopeBudgetOut]
    upcoming_recurrences: list[UpcomingRecurrenceOut]
