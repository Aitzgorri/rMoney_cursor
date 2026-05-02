"""
rMoney backend — FastAPI application entry point.
"""

import logging
import logging.handlers
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import APP_VERSION, settings
from middleware.auth import JWTMiddleware
from routers import (
    accounts,
    app_settings,
    auth,
    backup,
    categories,
    category_budget,
    dashboard,
    envelope_budget,
    envelopes,
    export_,
    import_,
    import_profiles,
    payees,
    plans,
    recurrences,
    transactions,
    wizard,
)
from services.backup import run_scheduled_backup


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------


def _configure_logging() -> None:
    """
    Configure structlog with:
      - Console handler: human-readable ColourRenderer output
      - File handler: JSON lines, daily rotation, 30-day retention

    Both handlers share the same set of pre-processors via
    structlog.stdlib.ProcessorFormatter so structlog events are
    enriched once and then rendered differently per handler.
    """
    level = getattr(logging, settings.log_level.upper(), logging.INFO)

    settings.log_dir.mkdir(parents=True, exist_ok=True)
    log_file = settings.log_dir / "rmoney.log"

    shared_processors: list = [
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processors=shared_processors + [structlog.dev.ConsoleRenderer()],
        )
    )

    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_file,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
        utc=True,
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processors=shared_processors + [structlog.processors.JSONRenderer()],
        )
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(console_handler)
    root.addHandler(file_handler)
    root.setLevel(level)

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


_configure_logging()
log = structlog.get_logger()


# ---------------------------------------------------------------------------
# Database migration
# ---------------------------------------------------------------------------


def _run_migrations() -> None:
    """
    Run any pending Alembic migrations against the configured database.

    Safe to call on every startup — Alembic is idempotent (no-ops when the
    schema is already current).

    When running as a PyInstaller bundle, alembic.ini and the alembic/
    directory are extracted to sys._MEIPASS; from source they live alongside
    this file in the backend/ directory.
    """
    from alembic import command
    from alembic.config import Config

    base = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).parent
    ini_path = base / "alembic.ini"

    alembic_cfg = Config(str(ini_path))
    # Override so the path is absolute regardless of working directory.
    alembic_cfg.set_main_option("script_location", str(base / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{settings.db_path}")

    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    command.upgrade(alembic_cfg, "head")
    log.info("migrations_applied")


def _ensure_default_envelopes_db() -> None:
    """Create system envelope rows and backfill NULL transaction envelope_id (Phase 15)."""
    from database import SessionLocal
    from services.default_envelopes import (
        backfill_null_transaction_envelopes,
        get_default_envelope_ids,
    )

    db = SessionLocal()
    try:
        get_default_envelope_ids(db)
        backfill_null_transaction_envelopes(db)
        db.commit()
        log.info("default_envelopes_ready")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _ensure_default_categories_db() -> None:
    """Seed example categories when the table is empty (Phase 15)."""
    from database import SessionLocal
    from services.default_categories import ensure_default_categories

    db = SessionLocal()
    try:
        if ensure_default_categories(db):
            db.commit()
            log.info("default_categories_seeded")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Lifespan — scheduler start / stop
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    _run_migrations()
    _ensure_default_envelopes_db()
    _ensure_default_categories_db()

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_scheduled_backup,
        "cron",
        hour=0,
        minute=0,
        kwargs={
            "db_path": settings.db_path,
            "backup_dir": settings.backup_dir,
            "max_age_days": settings.backup_max_days,
        },
    )
    scheduler.start()
    log.info(
        "rmoney_starting",
        host=settings.host,
        port=settings.port,
        db=str(settings.db_path),
        log=str(settings.log_dir / "rmoney.log"),
    )
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        log.info("rmoney_stopped")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------


app = FastAPI(
    title="rMoney",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(JWTMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "tauri://localhost"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(wizard.router)
app.include_router(app_settings.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(accounts.router)
app.include_router(payees.router)
app.include_router(categories.router)
app.include_router(envelopes.router)
app.include_router(recurrences.router)
app.include_router(transactions.router)
app.include_router(plans.router)
app.include_router(category_budget.router)
app.include_router(envelope_budget.router)
app.include_router(export_.router)
app.include_router(import_.router)
app.include_router(import_profiles.router)
app.include_router(backup.router)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health")
async def health() -> dict:
    """Liveness probe — returns 200 OK when the server is up."""
    return {"status": "ok", "version": app.version}


# ---------------------------------------------------------------------------
# Entry point (used by PyInstaller .exe and direct `python main.py`)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.host, port=settings.port)
