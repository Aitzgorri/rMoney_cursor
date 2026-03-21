import pytest
from fastapi.testclient import TestClient


def test_create_and_get_account(client: TestClient):
    res = client.post("/accounts/", json={"name": "Savings", "currency": "EUR"})
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Savings"
    assert data["currency"] == "EUR"
    assert data["is_active"] is True

    res2 = client.get(f"/accounts/{data['id']}")
    assert res2.status_code == 200
    assert res2.json()["name"] == "Savings"


def test_list_accounts(client: TestClient):
    client.post("/accounts/", json={"name": "Checking", "currency": "EUR"})
    client.post("/accounts/", json={"name": "Cash", "currency": "USD"})
    res = client.get("/accounts/")
    assert res.status_code == 200
    assert len(res.json()) == 2


def test_list_accounts_active_only(client: TestClient):
    client.post("/accounts/", json={"name": "Active", "currency": "EUR", "is_active": True})
    r = client.post("/accounts/", json={"name": "Inactive", "currency": "EUR", "is_active": False})
    client.patch(f"/accounts/{r.json()['id']}", json={"is_active": False})
    res = client.get("/accounts/?active_only=true")
    names = [a["name"] for a in res.json()]
    assert "Active" in names
    assert "Inactive" not in names


def test_update_account(client: TestClient):
    r = client.post("/accounts/", json={"name": "Old Name", "currency": "EUR"})
    account_id = r.json()["id"]
    res = client.patch(f"/accounts/{account_id}", json={"name": "New Name"})
    assert res.status_code == 200
    assert res.json()["name"] == "New Name"
    assert res.json()["currency"] == "EUR"  # unchanged


def test_delete_account_no_transactions(client: TestClient):
    r = client.post("/accounts/", json={"name": "Temp", "currency": "EUR"})
    account_id = r.json()["id"]
    res = client.delete(f"/accounts/{account_id}")
    assert res.status_code == 204
    assert client.get(f"/accounts/{account_id}").status_code == 404


def test_delete_account_with_transactions_returns_409(client: TestClient):
    r = client.post("/accounts/", json={"name": "Used", "currency": "EUR"})
    account_id = r.json()["id"]
    client.post("/transactions/", json={
        "account_id": account_id, "date": "2024-01-01",
        "amount": "100.00", "currency": "EUR", "type": "income",
    })
    res = client.delete(f"/accounts/{account_id}")
    assert res.status_code == 409


def test_get_nonexistent_account_returns_404(client: TestClient):
    assert client.get("/accounts/99999").status_code == 404


def test_invalid_currency_returns_422(client: TestClient):
    res = client.post("/accounts/", json={"name": "Bad", "currency": "TOOLONG"})
    assert res.status_code == 422
