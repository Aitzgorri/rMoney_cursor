from datetime import datetime
from decimal import Decimal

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
    #: Ledger-derived available amount (income + transfers in − expenses − transfers out).
    available_balance: Decimal = Decimal(0)
    created_at: datetime
    updated_at: datetime


class EnvelopeDeletionItem(BaseModel):
    id: int
    display_path: str


class EnvelopeDeletionImpactOut(BaseModel):
    """Envelopes that would be removed when deleting the target (itself + all descendants)."""

    envelopes: list[EnvelopeDeletionItem]
