"""Settings: planning_period_start_day."""

from fastapi.testclient import TestClient


def _complete_wizard(client: TestClient) -> None:
    client.post(
        "/wizard/complete",
        json={
            "locale": "en-GB",
            "base_currency": "EUR",
            "date_format": "YYYY-MM-DD",
            "theme": "system",
            "network_mode": False,
        },
    )


def test_get_settings_includes_planning_period_start_day(client: TestClient):
    _complete_wizard(client)
    res = client.get("/settings/")
    assert res.status_code == 200
    assert res.json()["planning_period_start_day"] == 1


def test_patch_planning_period_start_day(client: TestClient):
    _complete_wizard(client)
    res = client.patch("/settings/", json={"planning_period_start_day": 15})
    assert res.status_code == 200
    assert res.json()["planning_period_start_day"] == 15


def test_patch_planning_period_start_day_invalid(client: TestClient):
    _complete_wizard(client)
    res = client.patch("/settings/", json={"planning_period_start_day": 32})
    assert res.status_code == 422
