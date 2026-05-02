"""Tests for GET /dashboard/ endpoint."""

import datetime
from fastapi.testclient import TestClient


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_account(client, name="Checking", currency="EUR"):
    return client.post("/accounts/", json={"name": name, "currency": currency}).json()


def _make_transaction(client, account_id, amount, type_, date=None, **kwargs):
    date = date or str(datetime.date.today())
    payload = {
        "account_id": account_id,
        "date": date,
        "amount": str(amount),
        "currency": "EUR",
        "type": type_,
        **kwargs,
    }
    return client.post("/transactions/", json=payload).json()


def _make_envelope(client, name="Food"):
    return client.post("/envelopes/", json={"name": name}).json()


def _make_plan(client, envelope_id, amount, start_date=None, end_date=None):
    start_date = start_date or str(datetime.date.today().replace(day=1))
    payload = {
        "name": "Test plan",
        "envelope_id": envelope_id,
        "plan_type": "recurring",
        "period_type": "month",
        "amount": str(amount),
        "start_date": start_date,
    }
    if end_date:
        payload["end_date"] = end_date
    return client.post("/plans/", json=payload).json()


def _put_envelope_budget_planned(client, envelope_id, amount_monthly="200.00"):
    """Phase 15: dashboard ``planned`` comes from envelope worksheet leaf rows."""
    payload = {
        "incomes": [],
        "expenses": [
            {
                "name": "Budget line",
                "amount_monthly": amount_monthly,
                "envelope_id": envelope_id,
                "planning_frequency": "monthly",
                "sort_order": 0,
            },
        ],
    }
    res = client.put("/envelope-budget/sheet", json=payload)
    assert res.status_code == 200, res.text


# ── Tests: structure ───────────────────────────────────────────────────────────

def test_dashboard_empty_db(client: TestClient):
    """Fresh database returns valid empty structure."""
    res = client.get("/dashboard/")
    assert res.status_code == 200
    data = res.json()
    assert data["accounts"] == []
    assert data["recent_transactions"] == []
    assert data["envelope_budgets"] == []
    assert data["upcoming_recurrences"] == []
    assert "as_of" in data
    assert "planning_period_start" in data
    assert "planning_period_end" in data


def test_dashboard_planning_period_iso_dates(client: TestClient):
    res = client.get("/dashboard/")
    body = res.json()
    assert len(body["planning_period_start"]) == 10
    assert len(body["planning_period_end"]) == 10


# ── Tests: account balances ────────────────────────────────────────────────────

def test_account_balance_income_minus_expense(client: TestClient):
    acc = _make_account(client)
    _make_transaction(client, acc["id"], "1000.00", "income")
    _make_transaction(client, acc["id"], "250.00", "expense")

    data = client.get("/dashboard/").json()
    balances = {a["name"]: float(a["balance"]) for a in data["accounts"]}
    assert balances["Checking"] == 750.0


def test_account_balance_zero_when_no_transactions(client: TestClient):
    _make_account(client)
    data = client.get("/dashboard/").json()
    assert float(data["accounts"][0]["balance"]) == 0.0


def test_multiple_accounts_independent_balances(client: TestClient):
    a1 = _make_account(client, "Savings")
    a2 = _make_account(client, "Cash", "USD")
    _make_transaction(client, a1["id"], "500.00", "income")
    _make_transaction(client, a2["id"], "100.00", "income")
    _make_transaction(client, a2["id"], "30.00", "expense")

    data = client.get("/dashboard/").json()
    balances = {a["name"]: float(a["balance"]) for a in data["accounts"]}
    assert balances["Savings"] == 500.0
    assert balances["Cash"] == 70.0


def test_transfer_adjusts_both_account_balances(client: TestClient):
    a1 = _make_account(client, "Checking")
    a2 = _make_account(client, "Savings")
    _make_transaction(client, a1["id"], "1000.00", "income")
    client.post(
        "/transactions/",
        json={
            "account_id": a1["id"],
            "counterparty_account_id": a2["id"],
            "date": str(datetime.date.today()),
            "amount": "200.00",
            "currency": "EUR",
            "type": "transfer",
        },
    )
    data = client.get("/dashboard/").json()
    balances = {a["name"]: float(a["balance"]) for a in data["accounts"]}
    assert balances["Checking"] == 800.0
    assert balances["Savings"] == 200.0


def test_inactive_accounts_excluded(client: TestClient):
    acc = _make_account(client, "Closed")
    client.patch(f"/accounts/{acc['id']}", json={"is_active": False})

    data = client.get("/dashboard/").json()
    assert all(a["name"] != "Closed" for a in data["accounts"])


# ── Tests: recent transactions ─────────────────────────────────────────────────

def test_recent_transactions_limit_10(client: TestClient):
    acc = _make_account(client)
    for i in range(15):
        _make_transaction(client, acc["id"], f"{i + 1}.00", "expense")

    data = client.get("/dashboard/").json()
    assert len(data["recent_transactions"]) == 10


def test_recent_transactions_include_related_names(client: TestClient):
    acc = _make_account(client, "MyBank")
    cat = client.post("/categories/", json={"name": "Groceries", "type": "expense"}).json()
    env = _make_envelope(client, "Household")
    payee = client.post("/payees/", json={"name": "SuperShop"}).json()

    _make_transaction(
        client, acc["id"], "42.00", "expense",
        category_id=cat["id"],
        envelope_id=env["id"],
        payee_id=payee["id"],
        notes="Weekly shopping",
    )

    tx = client.get("/dashboard/").json()["recent_transactions"][0]
    assert tx["account_name"] == "MyBank"
    assert tx["category_name"] == "Groceries"
    assert tx["envelope_name"] == "Household"
    assert tx["payee_name"] == "SuperShop"
    assert tx["notes"] == "Weekly shopping"


def test_recent_transactions_default_envelope_when_unspecified(client: TestClient):
    acc = _make_account(client)
    _make_transaction(client, acc["id"], "10.00", "income")

    tx = client.get("/dashboard/").json()["recent_transactions"][0]
    assert tx["category_name"] is None
    assert tx["envelope_name"] == "Undistributed income"
    assert tx["payee_name"] is None


def test_recent_transactions_envelope_transfer_has_null_account_name(client: TestClient):
    acc = _make_account(client)
    und = next(
        e for e in client.get("/envelopes/").json() if e.get("system_role") == "undistributed_income"
    )
    food = _make_envelope(client, "FoodPot")
    client.post(
        "/transactions/",
        json={
            "account_id": acc["id"],
            "date": str(datetime.date.today()),
            "amount": "100.00",
            "currency": "EUR",
            "type": "income",
            "envelope_id": und["id"],
        },
    )
    client.post(
        "/transactions/",
        json={
            "date": str(datetime.date.today()),
            "amount": "25.00",
            "currency": "EUR",
            "type": "envelope_transfer",
            "source_envelope_id": und["id"],
            "envelope_id": food["id"],
        },
    )
    txs = client.get("/dashboard/").json()["recent_transactions"]
    env_tx = next(t for t in txs if t["type"] == "envelope_transfer")
    assert env_tx["account_name"] is None


def test_recent_transactions_newest_first(client: TestClient):
    acc = _make_account(client)
    _make_transaction(client, acc["id"], "1.00", "expense", date="2026-01-01")
    _make_transaction(client, acc["id"], "2.00", "expense", date="2026-03-01")

    txs = client.get("/dashboard/").json()["recent_transactions"]
    assert txs[0]["date"] == "2026-03-01"
    assert txs[1]["date"] == "2026-01-01"


# ── Tests: envelope budgets ────────────────────────────────────────────────────

def test_envelope_budget_planned_vs_spent(client: TestClient):
    acc = _make_account(client)
    env = _make_envelope(client, "Transport")
    _put_envelope_budget_planned(client, env["id"], "200.00")

    today = str(datetime.date.today())
    # Opening balance before current planning period (ledger before period start).
    _make_transaction(
        client,
        acc["id"],
        "200.00",
        "income",
        envelope_id=env["id"],
        date="2010-01-01",
    )
    _make_transaction(client, acc["id"], "60.00", "expense", envelope_id=env["id"], date=today)

    budgets = client.get("/dashboard/").json()["envelope_budgets"]
    assert len(budgets) == 1
    b = budgets[0]
    assert b["envelope_name"] == "Transport"
    assert float(b["planned"]) == 200.0
    assert float(b["spent"]) == 60.0
    assert float(b["usage_basis"]) == 200.0
    assert b["percent_used"] == 30.0


def test_envelope_budget_no_plan_shows_if_spending_exists(client: TestClient):
    """Envelope with spending but no plan still appears (spent > 0, planned = 0)."""
    acc = _make_account(client)
    env = _make_envelope(client, "Misc")
    today = str(datetime.date.today())
    _make_transaction(client, acc["id"], "25.00", "expense", envelope_id=env["id"], date=today)

    budgets = client.get("/dashboard/").json()["envelope_budgets"]
    assert len(budgets) == 1
    assert float(budgets[0]["spent"]) == 25.0
    assert float(budgets[0]["planned"]) == 0.0
    assert float(budgets[0]["usage_basis"]) == 0.0
    assert budgets[0]["percent_used"] == 100.0


def test_envelope_budget_percent_uses_opening_plus_period_deposits(client: TestClient):
    acc = _make_account(client)
    env = _make_envelope(client, "Pot")
    today = str(datetime.date.today())
    _make_transaction(
        client,
        acc["id"],
        "50.00",
        "income",
        envelope_id=env["id"],
        date="2010-06-01",
    )
    _make_transaction(
        client,
        acc["id"],
        "50.00",
        "income",
        envelope_id=env["id"],
        date=today,
    )
    _make_transaction(client, acc["id"], "90.00", "expense", envelope_id=env["id"], date=today)

    b = client.get("/dashboard/").json()["envelope_budgets"][0]
    assert float(b["usage_basis"]) == 100.0
    assert b["percent_used"] == 90.0


def test_envelope_spending_outside_month_excluded(client: TestClient):
    acc = _make_account(client)
    env = _make_envelope(client, "Food")
    _put_envelope_budget_planned(client, env["id"], "300.00")
    # Transaction from last year — must not appear in current month's spent
    _make_transaction(client, acc["id"], "100.00", "expense", envelope_id=env["id"], date="2025-01-01")

    budgets = client.get("/dashboard/").json()["envelope_budgets"]
    # Plan exists → envelope shows, but spent should be 0 for this month
    if budgets:
        assert float(budgets[0]["spent"]) == 0.0


# ── Tests: upcoming recurrences ───────────────────────────────────────────────

def test_upcoming_recurrence_within_horizon(client: TestClient):
    tomorrow = str(datetime.date.today() + datetime.timedelta(days=1))
    rec = client.post("/recurrences/", json={"frequency": "monthly", "next_due_date": tomorrow}).json()

    upcoming = client.get("/dashboard/").json()["upcoming_recurrences"]
    assert any(u["id"] == rec["id"] for u in upcoming)
    item = next(u for u in upcoming if u["id"] == rec["id"])
    assert item["days_until_due"] == 1
    assert item["frequency"] == "monthly"


def test_upcoming_recurrence_beyond_horizon_excluded(client: TestClient):
    far = str(datetime.date.today() + datetime.timedelta(days=30))
    client.post("/recurrences/", json={"frequency": "monthly", "next_due_date": far})

    assert client.get("/dashboard/").json()["upcoming_recurrences"] == []


def test_upcoming_recurrence_due_today_included(client: TestClient):
    today = str(datetime.date.today())
    rec = client.post("/recurrences/", json={"frequency": "weekly", "next_due_date": today}).json()

    upcoming = client.get("/dashboard/").json()["upcoming_recurrences"]
    assert any(u["id"] == rec["id"] and u["days_until_due"] == 0 for u in upcoming)


def test_upcoming_recurrence_expired_excluded(client: TestClient):
    yesterday = str(datetime.date.today() - datetime.timedelta(days=1))
    today = str(datetime.date.today())
    client.post("/recurrences/", json={
        "frequency": "monthly",
        "next_due_date": today,
        "end_date": yesterday,
    })

    assert client.get("/dashboard/").json()["upcoming_recurrences"] == []


def test_upcoming_recurrence_with_last_transaction_context(client: TestClient):
    acc = _make_account(client)
    tomorrow = str(datetime.date.today() + datetime.timedelta(days=1))
    rec = client.post("/recurrences/", json={"frequency": "monthly", "next_due_date": tomorrow}).json()
    _make_transaction(client, acc["id"], "99.50", "expense", recurrence_id=rec["id"], notes="Rent")

    upcoming = client.get("/dashboard/").json()["upcoming_recurrences"]
    item = next(u for u in upcoming if u["id"] == rec["id"])
    assert float(item["last_amount"]) == 99.5
    assert item["last_notes"] == "Rent"
    assert item["account_name"] == "Checking"
