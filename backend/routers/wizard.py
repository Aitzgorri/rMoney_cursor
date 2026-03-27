"""
First-run wizard router.

GET  /wizard/status   — returns { completed: bool }
POST /wizard/complete — writes locale/currency/theme to the settings table
                        and optionally flips network_mode in config.toml
"""

import structlog
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from config import settings as app_settings
from database import get_db
from models.finance import Setting
from schemas.envelope_usage_dot import DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON
from schemas.wizard import WizardCompleteIn, WizardStatusOut

log = structlog.get_logger()

router = APIRouter(prefix="/wizard", tags=["wizard"])


@router.get("/status", response_model=WizardStatusOut)
def wizard_status(db: Session = Depends(get_db)) -> WizardStatusOut:
    """Return whether the first-run wizard has been completed."""
    row = db.query(Setting).first()
    return WizardStatusOut(completed=row is not None)


@router.post("/complete", response_model=WizardStatusOut, status_code=200)
def wizard_complete(
    data: WizardCompleteIn,
    db: Session = Depends(get_db),
) -> WizardStatusOut:
    """
    Persist the wizard choices.

    - Writes locale, base_currency, date_format, and theme to the `settings`
      table (creates the row on first run; updates it on re-run).
    - Updates network_mode in config.toml and the in-process settings
      singleton so the change takes effect without a restart.
    """
    row = db.query(Setting).first()
    if row is None:
        row = Setting(
            base_currency=data.base_currency.upper(),
            locale=data.locale,
            date_format=data.date_format,
            theme=data.theme,
            envelope_usage_dot_rules_json=DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON,
        )
        db.add(row)
        log.info("wizard_first_run_complete", locale=data.locale, currency=data.base_currency)
    else:
        row.base_currency = data.base_currency.upper()
        row.locale = data.locale
        row.date_format = data.date_format
        row.theme = data.theme
        log.info("wizard_re_run_complete", locale=data.locale, currency=data.base_currency)

    db.commit()

    # Persist network_mode to config.toml if it changed.
    if app_settings.network_mode != data.network_mode:
        app_settings.network_mode = data.network_mode
        app_settings.save()
        log.info("wizard_network_mode_updated", network_mode=data.network_mode)

    return WizardStatusOut(completed=True)
