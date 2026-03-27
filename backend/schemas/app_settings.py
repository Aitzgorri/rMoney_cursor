"""Schemas for the user-facing application settings endpoints."""

from pydantic import BaseModel, ConfigDict, field_validator

from schemas.envelope_usage_dot import EnvelopeUsageDotRules


class AppSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base_currency: str
    locale: str
    date_format: str
    theme: str
    #: First day of each planning period (1–31). Default 1 = calendar month.
    planning_period_start_day: int = 1
    #: Dashboard envelope widget: colored dot by period usage % vs plan (see EnvelopeUsageDotRules).
    envelope_usage_dot_rules: EnvelopeUsageDotRules


class AppSettingUpdate(BaseModel):
    base_currency: str | None = None
    locale: str | None = None
    date_format: str | None = None
    theme: str | None = None
    planning_period_start_day: int | None = None
    envelope_usage_dot_rules: EnvelopeUsageDotRules | None = None

    @field_validator("planning_period_start_day")
    @classmethod
    def planning_day_range(cls, v: int | None) -> int | None:
        if v is not None and not (1 <= v <= 31):
            raise ValueError("planning_period_start_day must be between 1 and 31")
        return v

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
