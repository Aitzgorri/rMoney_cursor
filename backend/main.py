"""
rMoney backend — FastAPI application entry point.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routers import (
    accounts,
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


def _configure_logging() -> None:
    """Configure structlog with ISO timestamps and console rendering."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(message)s",
    )
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )


_configure_logging()
log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    log.info(
        "rmoney_starting",
        host=settings.host,
        port=settings.port,
        db=str(settings.db_path),
    )
    yield
    log.info("rmoney_stopped")


app = FastAPI(
    title="rMoney",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "tauri://localhost"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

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
