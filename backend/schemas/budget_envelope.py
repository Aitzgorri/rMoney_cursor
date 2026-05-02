"""Envelope budget worksheet + publish to recurrences / transactions."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from models.finance import RecurrenceFrequency

_INCOME_FREQS = frozenset({"monthly", "quarterly", "yearly", "once"})


def income_amount_to_monthly(amount: Decimal, planning_frequency: str) -> Decimal:
    f = planning_frequency.strip().lower()
    if f == "monthly":
        return amount
    if f == "quarterly":
        return amount / Decimal(3)
    if f == "yearly":
        return amount / Decimal(12)
    if f == "once":
        return amount / Decimal(12)
    raise ValueError(f"invalid income planning_frequency: {planning_frequency!r}")


def income_monthly_to_display_amount(amount_monthly: Decimal, planning_frequency: str) -> Decimal:
    f = planning_frequency.strip().lower()
    if f == "monthly":
        return amount_monthly
    if f == "quarterly":
        return amount_monthly * Decimal(3)
    if f == "yearly":
        return amount_monthly * Decimal(12)
    if f == "once":
        return amount_monthly * Decimal(12)
    return amount_monthly


class EnvelopeBudgetIncomeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    planning_frequency: str = "monthly"
    amount_monthly: Decimal
    envelope_id: int
    sort_order: int
    recurrence_id: int | None
    account_id: int | None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def amount(self) -> Decimal:
        """Amount expressed in ``planning_frequency`` units (for forms)."""
        return income_monthly_to_display_amount(self.amount_monthly, self.planning_frequency)


class EnvelopeBudgetExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None
    name: str
    amount_monthly: Decimal | None
    planning_frequency: str
    envelope_id: int | None
    one_time_transfer_amount: Decimal | None = None
    sort_order: int
    recurrence_id: int | None
    created_at: datetime
    updated_at: datetime


class EnvelopeBudgetSheetOut(BaseModel):
    incomes: list[EnvelopeBudgetIncomeOut]
    expenses: list[EnvelopeBudgetExpenseOut]


class EnvelopeBudgetIncomeLineIn(BaseModel):
    """``amount`` is in ``planning_frequency`` units; or send legacy ``amount_monthly`` (monthly only)."""

    id: int | None = None
    name: str
    envelope_id: int
    sort_order: int = 0
    planning_frequency: str = "monthly"
    amount: Decimal | None = None
    amount_monthly: Decimal | None = None

    @field_validator("planning_frequency")
    @classmethod
    def income_freq_ok(cls, v: str) -> str:
        s = v.strip().lower()
        if s not in _INCOME_FREQS:
            raise ValueError("planning_frequency must be monthly, quarterly, yearly, or once")
        return s

    @model_validator(mode="after")
    def income_amount_present(self):
        if self.amount is None and self.amount_monthly is None:
            raise ValueError("Either amount or amount_monthly is required for each income line")
        return self

    def resolved_monthly_equivalent(self) -> Decimal:
        if self.amount is not None:
            return income_amount_to_monthly(self.amount, self.planning_frequency)
        assert self.amount_monthly is not None
        return self.amount_monthly


class EnvelopeBudgetExpenseLineIn(BaseModel):
    """Flat list in preorder: parent row before descendants. ``parent_index`` indexes this list."""

    id: int | None = None
    parent_index: int | None = Field(
        default=None,
        description="Index of parent row in this expenses array; null = root",
    )
    name: str
    amount_monthly: Decimal | None = None
    planning_frequency: str = "monthly"
    envelope_id: int | None = None
    one_time_transfer_amount: Decimal | None = None
    sort_order: int = 0

    @field_validator("planning_frequency")
    @classmethod
    def freq_ok(cls, v: str) -> str:
        s = v.strip().lower()
        if s not in ("monthly", "quarterly", "yearly"):
            raise ValueError("planning_frequency must be monthly, quarterly, or yearly")
        return s


class EnvelopeBudgetSheetPut(BaseModel):
    incomes: list[EnvelopeBudgetIncomeLineIn]
    expenses: list[EnvelopeBudgetExpenseLineIn]


class PublishIncomeIn(BaseModel):
    account_id: int
    frequency: RecurrenceFrequency = RecurrenceFrequency.monthly
    next_due_date: date
    end_date: date | None = None


class PublishExpenseIn(BaseModel):
    source_envelope_id: int
    since_date: date
