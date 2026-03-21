"""
Authentication and network-mode management endpoints.

POST  /auth/login             — exchange password for a JWT token
GET   /auth/status            — current auth configuration (no token required)
POST  /auth/password          — set or change the network password
PATCH /auth/network-mode      — enable / disable network mode
"""

import structlog
from fastapi import APIRouter, HTTPException

from config import settings
from schemas.auth import (
    AuthStatusResponse,
    LoginRequest,
    NetworkModeUpdate,
    SetupPasswordRequest,
    TokenResponse,
)
from services.auth import create_token, hash_password, verify_password

log = structlog.get_logger()
router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatusResponse)
async def get_auth_status() -> AuthStatusResponse:
    """Return the current authentication configuration. Always public."""
    return AuthStatusResponse(
        network_mode=settings.network_mode,
        password_configured=bool(settings.password_hash),
        jwt_expiry_hours=settings.jwt_expiry_hours,
    )


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest) -> TokenResponse:
    """
    Exchange a password for a JWT access token.

    In localhost mode a token is still issued (useful for frontends that
    always attach a token regardless of mode) — no password is required.
    In network mode the configured password must be correct.
    """
    if settings.network_mode:
        if not settings.password_hash:
            raise HTTPException(
                status_code=403,
                detail="Network mode is active but no password has been configured. "
                       "Call POST /auth/password first.",
            )
        if not verify_password(data.password, settings.password_hash):
            log.warning("login_failed", network_mode=True)
            raise HTTPException(status_code=401, detail="Invalid password")

    token = create_token(settings.jwt_secret, settings.jwt_expiry_hours)
    log.info("login_success", network_mode=settings.network_mode)
    return TokenResponse(access_token=token)


@router.post("/password", status_code=200)
async def setup_password(data: SetupPasswordRequest) -> dict:
    """
    Set or change the network password.

    - If no password is currently configured, the new password is accepted
      without a current_password.
    - If a password is already set, current_password must be supplied and
      must be correct.

    Note: this endpoint is protected by JWTMiddleware when network_mode=True,
    so in network mode the caller must already hold a valid token.
    """
    if settings.password_hash:
        if not data.current_password:
            raise HTTPException(
                status_code=422,
                detail="current_password is required when a password is already set",
            )
        if not verify_password(data.current_password, settings.password_hash):
            raise HTTPException(status_code=401, detail="Current password is incorrect")

    settings.password_hash = hash_password(data.new_password)
    settings.save()
    log.info("password_updated")
    return {"detail": "Password updated successfully"}


@router.patch("/network-mode", status_code=200)
async def set_network_mode(data: NetworkModeUpdate) -> dict:
    """
    Enable or disable network mode.

    When enabled: all non-exempt endpoints require a valid Bearer token.
    The binding address (host) is set at startup — restart the backend
    after enabling network mode and updating [server].host in config.toml
    to make it reachable from other devices.

    This endpoint is itself protected by JWTMiddleware when network_mode
    is currently True.
    """
    if data.enabled and not settings.password_hash:
        raise HTTPException(
            status_code=422,
            detail="Set a password with POST /auth/password before enabling network mode",
        )

    was_enabled = settings.network_mode
    settings.network_mode = data.enabled
    settings.save()
    log.info("network_mode_changed", enabled=data.enabled)

    msg = "Network mode enabled" if data.enabled else "Network mode disabled"
    note = (
        " — update [server].host in config.toml and restart to accept remote connections"
        if data.enabled and not was_enabled
        else ""
    )
    return {"network_mode": settings.network_mode, "detail": msg + note}
