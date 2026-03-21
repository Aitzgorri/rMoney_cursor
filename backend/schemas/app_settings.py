"""Schemas for the user-facing application settings endpoints."""

from pydantic import BaseModel, ConfigDict, field_validator


class AppSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base_currency: str
    locale: str
    date_format: str
    theme: str


class AppSettingUpdate(BaseModel):
    base_currency: str | None = None
    locale: str | None = None
    date_format: str | None = None
    theme: str | None = None

    @field_validator("base_currency")
    @classmethod
    def currency_uppercase(cls, v: str | None) -> str | None:
        if v is not None and len(v) != 3:
            raise ValueError("currency must be a 3-letter ISO code")
        return v.upper() if v else v


class BackendInfoOut(BaseModel):
    version: str
    db_path: str
    backup_dir: str
    log_dir: str
    network_mode: bool
