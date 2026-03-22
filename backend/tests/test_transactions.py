import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def account_id(client: TestClient) -> int:
    r = client.post("/accounts/", json={"name": "Test Bank", "currency": "EUR"})
    return r.json()["id"]


def _tx(account_id: int, **overrides) -> dict:
    base = {
        "account_id": account_id, "date": "2024-06-15",
        "amount": "50.00", "currency": "EUR", "type": "expense",
    }
    return {**base, **overrides}


def test_create_and_get_transaction(client: TestClient, account_id: int):
    res = client.post("/transactions/", json=_tx(account_id, notes="Lunch"))
    assert res.status_code == 201
    tid = res.json()["id"]
    assert client.get(f"/transactions/{tid}").json()["notes"] == "Lunch"


def test_create_expense_without_envelope_uses_general_expenses(client: TestClient, account_id: int):
    res = client.post("/transactions/", json=_tx(account_id, envelope_id=None))
    assert res.status_code == 201
    body = res.json()
    envs = {e["id"]: e for e in client.get("/envelopes/").json()}
    assert envs[body["envelope_id"]]["system_role"] == "general_expenses"


def test_create_income_without_envelope_uses_undistributed_income(client: TestClient, account_id: int):
    res = client.post(
        "/transactions/",
        json=_tx(account_id, type="income", amount="100.00", envelope_id=None),
    )
    assert res.status_code == 201
    body = res.json()
    envs = {e["id"]: e for e in client.get("/envelopes/").json()}
    assert envs[body["envelope_id"]]["system_role"] == "undistributed_income"


def test_create_transaction_invalid_account(client: TestClient):
    res = client.post("/transactions/", json=_tx(99999))
    assert res.status_code == 404


def test_create_transaction_zero_amount_returns_422(client: TestClient, account_id: int):
    res = client.post("/transactions/", json=_tx(account_id, amount="0"))
    assert res.status_code == 422


def test_list_transactions_filter_by_type(client: TestClient, account_id: int):
    client.post("/transactions/", json=_tx(account_id, type="expense", amount="10"))
    client.post("/transactions/", json=_tx(account_id, type="income", amount="200"))
    res = client.get("/transactions/?type=expense")
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["type"] == "expense"


def test_list_transactions_filter_by_date_range(client: TestClient, account_id: int):
    client.post("/transactions/", json=_tx(account_id, date="2024-01-10", amount="10"))
    client.post("/transactions/", json=_tx(account_id, date="2024-06-15", amount="20"))
    client.post("/transactions/", json=_tx(account_id, date="2024-12-20", amount="30"))
    res = client.get("/transactions/?date_from=2024-03-01&date_to=2024-09-30")
    assert res.json()["total"] == 1


def test_list_transactions_pagination(client: TestClient, account_id: int):
    for i in range(5):
        client.post("/transactions/", json=_tx(account_id, amount=str(i + 1)))
    res = client.get("/transactions/?skip=0&limit=3")
    assert len(res.json()["items"]) == 3
    assert res.json()["total"] == 5


def test_update_transaction(client: TestClient, account_id: int):
    r = client.post("/transactions/", json=_tx(account_id, amount="100"))
    tid = r.json()["id"]
    res = client.patch(f"/transactions/{tid}", json={"amount": "200.50"})
    assert res.status_code == 200
    assert res.json()["amount"] == "200.500000"


def test_delete_transaction(client: TestClient, account_id: int):
    r = client.post("/transactions/", json=_tx(account_id))
    tid = r.json()["id"]
    assert client.delete(f"/transactions/{tid}").status_code == 204
    assert client.get(f"/transactions/{tid}").status_code == 404


def test_transaction_with_category_and_envelope(client: TestClient, account_id: int):
    cat = client.post("/categories/", json={"name": "Food"}).json()
    env = client.post("/envelopes/", json={"name": "Monthly Budget"}).json()
    res = client.post("/transactions/", json=_tx(
        account_id, category_id=cat["id"], envelope_id=env["id"]
    ))
    assert res.status_code == 201
    assert res.json()["category_id"] == cat["id"]
    assert res.json()["envelope_id"] == env["id"]
