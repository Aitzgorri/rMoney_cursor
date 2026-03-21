from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from models.finance import RecurrenceFrequency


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
