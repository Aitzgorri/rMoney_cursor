import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator

from models.finance import TransactionType


class TransactionCreate(BaseModel):
    account_id: int
    date: dt.date
    amount: Decimal
    currency: str
    type: TransactionType
    category_id: int | None = None
    envelope_id: int | None = None
    payee_id: int | None = None
    notes: str | None = None
    recurrence_id: int | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be greater than zero")
        return v

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        if len(v) != 3:
            raise ValueError("currency must be a 3-letter ISO code")
        return v.upper()


class TransactionUpdate(BaseModel):
    account_id: int | None = None
    date: dt.date | None = None
    amount: Decimal | None = None
    currency: str | None = None
    type: TransactionType | None = None
    category_id: int | None = None
    envelope_id: int | None = None
    payee_id: int | None = None
    notes: str | None = None
    recurrence_id: int | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v <= 0:
            raise ValueError("amount must be greater than zero")
        return v


class TransactionOut(TransactionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: dt.datetime
    updated_at: dt.datetime


class TransactionListOut(BaseModel):
    """Paginated transaction list response."""

    total: int
    items: list[TransactionOut]
