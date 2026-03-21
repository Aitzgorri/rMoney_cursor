from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator

from models.finance import PeriodType, PlanType


class PlanCreate(BaseModel):
    name: str
    category_id: int | None = None
    envelope_id: int | None = None
    plan_type: PlanType
    period_type: PeriodType
    amount: Decimal
    start_date: date
    end_date: date | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be greater than zero")
        return v


class PlanUpdate(BaseModel):
    name: str | None = None
    category_id: int | None = None
    envelope_id: int | None = None
    plan_type: PlanType | None = None
    period_type: PeriodType | None = None
    amount: Decimal | None = None
    start_date: date | None = None
    end_date: date | None = None


class PlanOut(PlanCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
