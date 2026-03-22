"""
Shared pytest fixtures.

Each test that uses `client` gets its own transaction that is rolled back
after the test completes — full isolation with no test-order dependencies.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import models  # noqa: F401 — registers all ORM models with Base
from database import Base, get_db
from main import app
from services.default_envelopes import get_default_envelope_ids

_TEST_DB_URL = "sqlite://"  # pure in-memory; discarded when the process exits


@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(_TEST_DB_URL, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragmas(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture()
def db(test_engine):
    """Yields a session whose changes are rolled back after each test."""
    connection = test_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()
    yield session
    session.close()
    if transaction.is_active:
        transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db):
    """TestClient wired to the isolated test database session."""
    get_default_envelope_ids(db)
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
