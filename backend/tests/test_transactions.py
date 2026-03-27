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


def test_create_expense_without_account_id_returns_422(client: TestClient):
    res = client.post(
        "/transactions/",
        json={
            "date": "2024-06-15",
            "amount": "10.00",
            "currency": "EUR",
            "type": "expense",
        },
    )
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


def test_create_transfer_between_accounts(client: TestClient):
    a1 = client.post("/accounts/", json={"name": "From Acc", "currency": "EUR"}).json()
    a2 = client.post("/accounts/", json={"name": "To Acc", "currency": "EUR"}).json()
    res = client.post(
        "/transactions/",
        json={
            "account_id": a1["id"],
            "counterparty_account_id": a2["id"],
            "date": "2024-06-01",
            "amount": "75.00",
            "currency": "EUR",
            "type": "transfer",
            "notes": "Move cash",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["type"] == "transfer"
    assert body["counterparty_account_id"] == a2["id"]
    assert body["envelope_id"] is None
    assert body["category_id"] is None


def test_create_transfer_same_account_returns_422(client: TestClient, account_id: int):
    res = client.post(
        "/transactions/",
        json={
            "account_id": account_id,
            "counterparty_account_id": account_id,
            "date": "2024-06-01",
            "amount": "10.00",
            "currency": "EUR",
            "type": "transfer",
        },
    )
    assert res.status_code == 422


def test_create_transfer_currency_mismatch_returns_400(client: TestClient):
    a1 = client.post("/accounts/", json={"name": "EUR Acc", "currency": "EUR"}).json()
    a2 = client.post("/accounts/", json={"name": "USD Acc", "currency": "USD"}).json()
    res = client.post(
        "/transactions/",
        json={
            "account_id": a1["id"],
            "counterparty_account_id": a2["id"],
            "date": "2024-06-01",
            "amount": "10.00",
            "currency": "EUR",
            "type": "transfer",
        },
    )
    assert res.status_code == 400


def _envelope_by_role(client: TestClient, role: str) -> dict:
    for e in client.get("/envelopes/").json():
        if e.get("system_role") == role:
            return e
    raise AssertionError(f"no envelope with system_role={role}")


def test_create_envelope_transfer_moves_available_balance(client: TestClient, account_id: int):
    und = _envelope_by_role(client, "undistributed_income")
    food = client.post("/envelopes/", json={"name": "Food Pot"}).json()
    client.post(
        "/transactions/",
        json={
            "account_id": account_id,
            "date": "2024-06-01",
            "amount": "100.00",
            "currency": "EUR",
            "type": "income",
            "envelope_id": und["id"],
        },
    )
    res = client.post(
        "/transactions/",
        json={
            "date": "2024-06-02",
            "amount": "40.00",
            "currency": "EUR",
            "type": "envelope_transfer",
            "source_envelope_id": und["id"],
            "envelope_id": food["id"],
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["type"] == "envelope_transfer"
    assert body["account_id"] is None
    assert body["source_envelope_id"] == und["id"]
    assert body["envelope_id"] == food["id"]
    assert body["category_id"] is None
    by_id = {e["id"]: e for e in client.get("/envelopes/").json()}
    assert float(by_id[und["id"]]["available_balance"]) == 60.0
    assert float(by_id[food["id"]]["available_balance"]) == 40.0


def test_envelope_transfer_allows_negative_source_balance(client: TestClient, account_id: int):
    und = _envelope_by_role(client, "undistributed_income")
    food = client.post("/envelopes/", json={"name": "Sink"}).json()
    client.post(
        "/transactions/",
        json={
            "account_id": account_id,
            "date": "2024-06-01",
            "amount": "10.00",
            "currency": "EUR",
            "type": "income",
            "envelope_id": und["id"],
        },
    )
    res = client.post(
        "/transactions/",
        json={
            "date": "2024-06-02",
            "amount": "50.00",
            "currency": "EUR",
            "type": "envelope_transfer",
            "source_envelope_id": und["id"],
            "envelope_id": food["id"],
        },
    )
    assert res.status_code == 201
    by_id = {e["id"]: e for e in client.get("/envelopes/").json()}
    assert float(by_id[und["id"]]["available_balance"]) == -40.0
    assert float(by_id[food["id"]]["available_balance"]) == 50.0


def test_list_transactions_filter_envelope_matches_source_or_dest(client: TestClient, account_id: int):
    und = _envelope_by_role(client, "undistributed_income")
    a = client.post("/envelopes/", json={"name": "A"}).json()
    b = client.post("/envelopes/", json={"name": "B"}).json()
    client.post(
        "/transactions/",
        json={
            "account_id": account_id,
            "date": "2024-06-01",
            "amount": "100.00",
            "currency": "EUR",
            "type": "income",
            "envelope_id": und["id"],
        },
    )
    client.post(
        "/transactions/",
        json={
            "date": "2024-06-02",
            "amount": "30.00",
            "currency": "EUR",
            "type": "envelope_transfer",
            "source_envelope_id": und["id"],
            "envelope_id": a["id"],
        },
    )
    r_und = client.get(f"/transactions/?envelope_id={und['id']}")
    r_a = client.get(f"/transactions/?envelope_id={a['id']}")
    assert r_und.json()["total"] == 2
    assert r_a.json()["total"] == 1
    r_b = client.get(f"/transactions/?envelope_id={b['id']}")
    assert r_b.json()["total"] == 0


def test_list_transactions_includes_transfer_by_counterparty_account(client: TestClient):
    a1 = client.post("/accounts/", json={"name": "A", "currency": "EUR"}).json()
    a2 = client.post("/accounts/", json={"name": "B", "currency": "EUR"}).json()
    client.post(
        "/transactions/",
        json={
            "account_id": a1["id"],
            "counterparty_account_id": a2["id"],
            "date": "2024-06-01",
            "amount": "20.00",
            "currency": "EUR",
            "type": "transfer",
        },
    )
    r1 = client.get(f"/transactions/?account_id={a1['id']}")
    r2 = client.get(f"/transactions/?account_id={a2['id']}")
    assert r1.json()["total"] == 1
    assert r2.json()["total"] == 1
