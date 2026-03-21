import pytest
from fastapi.testclient import TestClient


def _plan(**overrides) -> dict:
    base = {
        "name": "Monthly Food Budget",
        "plan_type": "recurring",
        "period_type": "month",
        "amount": "500.00",
        "start_date": "2024-01-01",
    }
    return {**base, **overrides}


def test_create_and_get_plan(client: TestClient):
    res = client.post("/plans/", json=_plan())
    assert res.status_code == 201
    pid = res.json()["id"]
    assert client.get(f"/plans/{pid}").json()["name"] == "Monthly Food Budget"


def test_plan_zero_amount_returns_422(client: TestClient):
    res = client.post("/plans/", json=_plan(amount="0"))
    assert res.status_code == 422


def test_list_plans_filter_by_type(client: TestClient):
    client.post("/plans/", json=_plan(name="A", plan_type="recurring"))
    client.post("/plans/", json=_plan(name="B", plan_type="one_off"))
    res = client.get("/plans/?plan_type=recurring")
    assert all(p["plan_type"] == "recurring" for p in res.json())


def test_list_plans_filter_by_envelope(client: TestClient):
    env = client.post("/envelopes/", json={"name": "Groceries"}).json()
    client.post("/plans/", json=_plan(name="With Env", envelope_id=env["id"]))
    client.post("/plans/", json=_plan(name="Without Env"))
    res = client.get(f"/plans/?envelope_id={env['id']}")
    assert len(res.json()) == 1
    assert res.json()[0]["envelope_id"] == env["id"]


def test_update_plan(client: TestClient):
    r = client.post("/plans/", json=_plan(amount="300"))
    pid = r.json()["id"]
    res = client.patch(f"/plans/{pid}", json={"amount": "450.00"})
    assert res.status_code == 200
    assert float(res.json()["amount"]) == pytest.approx(450.0)


def test_delete_plan(client: TestClient):
    r = client.post("/plans/", json=_plan())
    pid = r.json()["id"]
    assert client.delete(f"/plans/{pid}").status_code == 204
    assert client.get(f"/plans/{pid}").status_code == 404


def test_get_nonexistent_plan_returns_404(client: TestClient):
    assert client.get("/plans/99999").status_code == 404
