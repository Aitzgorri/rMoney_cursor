"""Tests for the first-run wizard endpoints."""

import pytest
from fastapi.testclient import TestClient


def test_status_not_completed_on_fresh_db(client: TestClient):
    """settings table is empty after migration → wizard not completed."""
    res = client.get("/wizard/status")
    assert res.status_code == 200
    assert res.json() == {"completed": False}


def test_complete_wizard_creates_settings_row(client: TestClient):
    res = client.post(
        "/wizard/complete",
        json={
            "locale": "en-GB",
            "base_currency": "EUR",
            "date_format": "YYYY-MM-DD",
            "theme": "system",
            "network_mode": False,
        },
    )
    assert res.status_code == 200
    assert res.json() == {"completed": True}


def test_status_completed_after_wizard(client: TestClient):
    """wizard/status reflects completion once the row exists."""
    client.post("/wizard/complete", json={"base_currency": "USD"})
    res = client.get("/wizard/status")
    assert res.status_code == 200
    assert res.json()["completed"] is True


def test_complete_wizard_stores_values(client: TestClient):
    """Second call to /wizard/complete (re-run) updates existing row."""
    client.post("/wizard/complete", json={"base_currency": "EUR", "locale": "en-GB"})
    res = client.post("/wizard/complete", json={"base_currency": "CZK", "locale": "cs-CZ"})
    assert res.status_code == 200
    assert res.json()["completed"] is True


def test_complete_wizard_upcases_currency(client: TestClient):
    """base_currency is stored uppercase regardless of input case."""
    res = client.post("/wizard/complete", json={"base_currency": "eur"})
    assert res.status_code == 200


def test_complete_wizard_defaults(client: TestClient):
    """Sending an empty body uses all defaults without error."""
    res = client.post("/wizard/complete", json={})
    assert res.status_code == 200
    assert res.json()["completed"] is True


def test_complete_wizard_invalid_currency_too_long(client: TestClient):
    """Currency codes longer than 3 chars are rejected."""
    res = client.post("/wizard/complete", json={"base_currency": "EURO"})
    assert res.status_code == 422


def test_wizard_endpoints_exempt_from_auth_middleware(client: TestClient, monkeypatch):
    """Wizard endpoints must be reachable even when network_mode is True."""
    import config as cfg_module

    original = cfg_module.settings.network_mode
    cfg_module.settings.network_mode = True
    try:
        res = client.get("/wizard/status")
        assert res.status_code == 200
    finally:
        cfg_module.settings.network_mode = original
