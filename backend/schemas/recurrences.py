from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from models.finance import RecurrenceFrequency, TransactionType


class RecurrenceSampleTransactionOut(BaseModel):
    """Shape of the linked template transaction (latest by id when several share the recurrence)."""

    model_config = ConfigDict(from_attributes=True)

    type: TransactionType
    amount: str
    currency: str
    notes: str | None = None
    account_id: int | None = None
    category_id: int | None = None
    envelope_id: int | None = None
    source_envelope_id: int | None = None
    payee_id: int | None = None
    counterparty_account_id: int | None = None


class RecurrenceCreate(BaseModel):
    frequency: RecurrenceFrequency
    next_due_date: date
    end_date: date | None = None


class RecurrenceUpdate(BaseModel):
    frequency: RecurrenceFrequency | None = None
    next_due_date: date | None = None
    end_date: date | None = None


class RecurrenceOut(RecurrenceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    #: Present when at least one transaction links to this recurrence (latest by id if several).
    sample_transaction: RecurrenceSampleTransactionOut | None = None
