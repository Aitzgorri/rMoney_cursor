"""Pydantic schemas for authentication endpoints."""

from pydantic import BaseModel, field_validator


class LoginRequest(BaseModel):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SetupPasswordRequest(BaseModel):
    new_password: str
    current_password: str | None = None

    @field_validator("new_password")
    @classmethod
    def password_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("password must not be blank")
        return v


class NetworkModeUpdate(BaseModel):
    enabled: bool


class AuthStatusResponse(BaseModel):
    network_mode: bool
    password_configured: bool
    jwt_expiry_hours: int
