from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EnvelopeCreate(BaseModel):
    name: str


class EnvelopeUpdate(BaseModel):
    name: str | None = None


class EnvelopeOut(EnvelopeCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
