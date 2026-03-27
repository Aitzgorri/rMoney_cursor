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


def test_get_settings_includes_envelope_usage_dot_rules(client: TestClient):
    _complete_wizard(client)
    res = client.get("/settings/")
    assert res.status_code == 200
    rules = res.json()["envelope_usage_dot_rules"]
    assert rules["negative_balance_color"] == "red"
    assert len(rules["bands"]) == 3
    assert rules["bands"][0]["max_percent"] == 80
    assert rules["bands"][0]["color"] == "emerald"
    assert rules["bands"][1]["max_percent"] == 100
    assert rules["bands"][1]["color"] == "orange"
    assert rules["bands"][2]["max_percent"] is None
    assert rules["bands"][2]["color"] == "red"


def test_patch_envelope_usage_dot_rules(client: TestClient):
    _complete_wizard(client)
    body = {
        "envelope_usage_dot_rules": {
            "negative_balance_color": "red",
            "bands": [
                {"max_percent": 50, "color": "emerald"},
                {"max_percent": None, "color": "red"},
            ],
        }
    }
    res = client.patch("/settings/", json=body)
    assert res.status_code == 200
    got = res.json()["envelope_usage_dot_rules"]
    assert got["bands"][0]["max_percent"] == 50
    assert got["bands"][1]["max_percent"] is None


def test_patch_envelope_usage_dot_rules_invalid_catch_all(client: TestClient):
    _complete_wizard(client)
    res = client.patch(
        "/settings/",
        json={
            "envelope_usage_dot_rules": {
                "negative_balance_color": "red",
                "bands": [{"max_percent": 100, "color": "orange"}],
            }
        },
    )
    assert res.status_code == 422


def test_patch_planning_period_start_day(client: TestClient):
    _complete_wizard(client)
    res = client.patch("/settings/", json={"planning_period_start_day": 15})
    assert res.status_code == 200
    assert res.json()["planning_period_start_day"] == 15


def test_patch_planning_period_start_day_invalid(client: TestClient):
    _complete_wizard(client)
    res = client.patch("/settings/", json={"planning_period_start_day": 32})
    assert res.status_code == 422
