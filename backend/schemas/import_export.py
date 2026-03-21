"""Schemas for import / export endpoints."""

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator

from models.finance import TransactionType
from schemas.transactions import TransactionCreate, TransactionOut


# ---------------------------------------------------------------------------
# Import profiles
# ---------------------------------------------------------------------------


class ImportProfileCreate(BaseModel):
    name: str
    source: str
    field_mappings: str = "{}"


class ImportProfileUpdate(BaseModel):
    name: str | None = None
    source: str | None = None
    field_mappings: str | None = None


class ImportProfileOut(ImportProfileCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: dt.datetime
    updated_at: dt.datetime


# ---------------------------------------------------------------------------
# CSV column mapping
# ---------------------------------------------------------------------------


class CsvColumnMapping(BaseModel):
    """
    Describes how to map CSV columns to transaction fields.

    amount_col must contain numeric values. If the amount is negative it is
    treated as an expense; if positive as income — unless type_col is provided.

    If type_col is provided, rows whose value equals income_value are treated
    as income; all other values are treated as expense.
    """

    account_id: int
    date_col: str
    amount_col: str
    date_format: str = "%Y-%m-%d"
    currency: str = "EUR"
    type_col: str | None = None
    income_value: str = "income"
    description_col: str | None = None
    payee_col: str | None = None
    notes_col: str | None = None

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        return v.upper()


# ---------------------------------------------------------------------------
# Preview / confirm
# ---------------------------------------------------------------------------


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportPreviewOut(BaseModel):
    rows_total: int
    rows_valid: int
    rows_duplicate: int
    rows_invalid: int
    valid: list[TransactionCreate]
    duplicate_indices: list[int]
    errors: list[ImportRowError]


class ImportConfirmIn(BaseModel):
    transactions: list[TransactionCreate]


class ImportResultOut(BaseModel):
    inserted: int
    skipped_duplicates: int
