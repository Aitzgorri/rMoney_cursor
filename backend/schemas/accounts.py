from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class AccountCreate(BaseModel):
    name: str
    account_type: str = "bank"
    currency: str = "EUR"
    description: str | None = None
    is_active: bool = True

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        if len(v) != 3:
            raise ValueError("currency must be a 3-letter ISO code")
        return v.upper()


class AccountUpdate(BaseModel):
    name: str | None = None
    account_type: str | None = None
    currency: str | None = None
    description: str | None = None
    is_active: bool | None = None

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str | None) -> str | None:
        if v is not None and len(v) != 3:
            raise ValueError("currency must be a 3-letter ISO code")
        return v.upper() if v else v


class AccountOut(AccountCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
