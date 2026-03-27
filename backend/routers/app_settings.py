"""
Application settings endpoints.

GET  /settings/       — return current user preferences from the settings table
PATCH /settings/      — update user preferences
GET  /settings/info   — return system / path info (read-only, from config)
"""

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from config import APP_VERSION, settings as app_settings
from database import get_db
from models.finance import Setting
from schemas.app_settings import AppSettingOut, AppSettingUpdate, BackendInfoOut
from schemas.envelope_usage_dot import (
    DEFAULT_ENVELOPE_USAGE_DOT_RULES,
    parse_envelope_usage_dot_rules,
)

log = structlog.get_logger()
router = APIRouter(prefix="/settings", tags=["settings"])


def _setting_row_to_out(row: Setting) -> AppSettingOut:
    raw = getattr(row, "envelope_usage_dot_rules_json", None)
    rules = parse_envelope_usage_dot_rules(raw if isinstance(raw, str) else None)
    return AppSettingOut(
        base_currency=row.base_currency,
        locale=row.locale,
        date_format=row.date_format,
        theme=row.theme,
        planning_period_start_day=row.planning_period_start_day,
        envelope_usage_dot_rules=rules,
    )


@router.get("/", response_model=AppSettingOut)
def get_settings(db: Session = Depends(get_db)) -> AppSettingOut:
    """Return the current user preferences stored in the settings table."""
    row = db.query(Setting).first()
    if row is None:
        # Return safe defaults before the wizard has run.
        return AppSettingOut(
            base_currency="EUR",
            locale="en-GB",
            date_format="YYYY-MM-DD",
            theme="system",
            planning_period_start_day=1,
            envelope_usage_dot_rules=DEFAULT_ENVELOPE_USAGE_DOT_RULES.model_copy(
                deep=True
            ),
        )
    return _setting_row_to_out(row)


@router.patch("/", response_model=AppSettingOut)
def update_settings(
    data: AppSettingUpdate,
    db: Session = Depends(get_db),
) -> AppSettingOut:
    """Update one or more user preferences."""
    row = db.query(Setting).first()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Settings row not found — complete the setup wizard first.",
        )
    if data.base_currency is not None:
        row.base_currency = data.base_currency
    if data.locale is not None:
        row.locale = data.locale
    if data.date_format is not None:
        row.date_format = data.date_format
    if data.theme is not None:
        row.theme = data.theme
    if data.planning_period_start_day is not None:
        row.planning_period_start_day = data.planning_period_start_day
    if data.envelope_usage_dot_rules is not None:
        row.envelope_usage_dot_rules_json = data.envelope_usage_dot_rules.model_dump_json()
    db.commit()
    db.refresh(row)
    log.info("settings_updated", currency=row.base_currency, locale=row.locale)
    return _setting_row_to_out(row)


@router.get("/info", response_model=BackendInfoOut)
def get_info() -> BackendInfoOut:
    """Return read-only system information (file paths, version, network mode)."""
    return BackendInfoOut(
        version=APP_VERSION,
        db_path=str(app_settings.db_path),
        backup_dir=str(app_settings.backup_dir),
        log_dir=str(app_settings.log_dir),
        network_mode=app_settings.network_mode,
    )
