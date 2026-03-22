from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EnvelopeCreate(BaseModel):
    name: str
    parent_id: int | None = None


class EnvelopeUpdate(BaseModel):
    name: str | None = None
    parent_id: int | None = None


class EnvelopeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None
    display_path: str
    #: ``undistributed_income`` / ``general_expenses`` for built-in envelopes; else ``None``.
    system_role: str | None = None
    created_at: datetime
    updated_at: datetime


class EnvelopeDeletionItem(BaseModel):
    id: int
    display_path: str


class EnvelopeDeletionImpactOut(BaseModel):
    """Envelopes that would be removed when deleting the target (itself + all descendants)."""

    envelopes: list[EnvelopeDeletionItem]
