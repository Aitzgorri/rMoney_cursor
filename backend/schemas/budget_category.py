"""Category budget: planned amounts vs actual transactions (no envelopes)."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CategoryBudgetEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    entry_kind: str = Field(description="'period' or 'year'")
    year_value: int = Field(description="0 for period template; else calendar year")
    amount: Decimal
    created_at: datetime
    updated_at: datetime


class CategoryBudgetEntryCreate(BaseModel):
    category_id: int
    entry_kind: str
    year_value: int = 0
    amount: Decimal

    @field_validator("entry_kind")
    @classmethod
    def kind_ok(cls, v: str) -> str:
        s = v.strip().lower()
        if s not in ("period", "year"):
            raise ValueError("entry_kind must be 'period' or 'year'")
        return s

    @model_validator(mode="after")
    def year_matches_kind(self):
        if self.entry_kind == "period" and self.year_value != 0:
            raise ValueError("year_value must be 0 for period entries")
        if self.entry_kind == "year" and not (1900 <= self.year_value <= 9999):
            raise ValueError("year_value must be a calendar year")
        return self


class CategoryBudgetEntryUpdate(BaseModel):
    amount: Decimal | None = None


class CategoryBudgetReportRowOut(BaseModel):
    category_id: int
    category_name: str
    category_type: str
    planned: Decimal
    actual: Decimal
    variance: Decimal


class CategoryBudgetReportOut(BaseModel):
    view: str
    calendar_year: int | None = None
    period_start: str | None = None
    period_end: str | None = None
    rows: list[CategoryBudgetReportRowOut]
