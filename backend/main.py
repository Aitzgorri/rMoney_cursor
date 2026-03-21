"""
rMoney backend — FastAPI application entry point.
"""

import logging
import logging.handlers
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from middleware.auth import JWTMiddleware
from routers import (
    accounts,
    auth,
    backup,
    categories,
    envelopes,
    export_,
    import_,
    import_profiles,
    payees,
    plans,
    recurrences,
    transactions,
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
# Lifespan — scheduler start / stop
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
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
    version="0.1.0",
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

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(payees.router)
app.include_router(categories.router)
app.include_router(envelopes.router)
app.include_router(recurrences.router)
app.include_router(transactions.router)
app.include_router(plans.router)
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
