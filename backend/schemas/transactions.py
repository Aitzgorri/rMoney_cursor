import datetime as dt
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from models.finance import TransactionType


class TransactionCreate(BaseModel):
    #: Omitted or null for ``envelope_transfer`` only.
    account_id: int | None = None
    date: dt.date
    amount: Decimal
    currency: str
    type: TransactionType
    category_id: int | None = None
    envelope_id: int | None = None
    #: Required when ``type`` is ``envelope_transfer`` (source envelope).
    source_envelope_id: int | None = None
    payee_id: int | None = None
    notes: str | None = None
    recurrence_id: int | None = None
    counterparty_account_id: int | None = None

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

    @model_validator(mode="after")
    def type_specific_rules(self) -> Self:
        if self.type == TransactionType.transfer:
            if self.counterparty_account_id is None:
                raise ValueError(
                    "counterparty_account_id is required for transfer transactions"
                )
            if self.counterparty_account_id == self.account_id:
                raise ValueError(
                    "transfer source and destination accounts must differ"
                )
            return self.model_copy(
                update={
                    "category_id": None,
                    "envelope_id": None,
                    "source_envelope_id": None,
                    "payee_id": None,
                    "recurrence_id": None,
                }
            )
        if self.type == TransactionType.envelope_transfer:
            if self.source_envelope_id is None or self.envelope_id is None:
                raise ValueError(
                    "source_envelope_id and envelope_id are required for envelope transfer"
                )
            if self.source_envelope_id == self.envelope_id:
                raise ValueError(
                    "envelope transfer source and destination envelopes must differ"
                )
            return self.model_copy(
                update={
                    "account_id": None,
                    "category_id": None,
                    "payee_id": None,
                    "recurrence_id": None,
                    "counterparty_account_id": None,
                }
            )
        if self.account_id is None:
            raise ValueError("account_id is required for this transaction type")
        if self.counterparty_account_id is not None:
            raise ValueError(
                "counterparty_account_id is only allowed for transfer transactions"
            )
        return self


class TransactionUpdate(BaseModel):
    account_id: int | None = None
    date: dt.date | None = None
    amount: Decimal | None = None
    currency: str | None = None
    type: TransactionType | None = None
    category_id: int | None = None
    envelope_id: int | None = None
    source_envelope_id: int | None = None
    payee_id: int | None = None
    notes: str | None = None
    recurrence_id: int | None = None
    counterparty_account_id: int | None = None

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
