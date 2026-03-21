"""Pydantic schemas for the first-run wizard."""

from pydantic import BaseModel, Field


class WizardStatusOut(BaseModel):
    completed: bool


class WizardCompleteIn(BaseModel):
    locale: str = Field(default="en-GB", max_length=20)
    base_currency: str = Field(default="EUR", min_length=3, max_length=3)
    date_format: str = Field(default="YYYY-MM-DD", max_length=30)
    theme: str = Field(default="system", max_length=20)
    network_mode: bool = False
