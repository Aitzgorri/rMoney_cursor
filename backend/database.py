"""
SQLAlchemy engine, session factory, and declarative base.

The database file path is read from config.toml via config.settings.
ORM models live in backend/models/ and are registered against Base.
"""

from collections.abc import Generator

import structlog
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import settings

log = structlog.get_logger()


def _make_engine():
    db_path = settings.db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{db_path}"
    log.info("database_init", path=str(db_path))
    return create_engine(url, connect_args={"check_same_thread": False})


engine = _make_engine()


@event.listens_for(engine, "connect")
def _enable_wal(dbapi_conn, _) -> None:
    """Enable WAL journal mode for safe concurrent reads and writes."""
    dbapi_conn.execute("PRAGMA journal_mode=WAL")
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
