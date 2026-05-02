"""Phase 15 category + envelope budget APIs."""

import datetime

import pytest
from fastapi.testclient import TestClient


def test_category_budget_entry_and_report_period(client: TestClient):
    cat = client.post("/categories/", json={"name": "CbTest", "type": "expense"}).json()
    cid = cat["id"]
    r = client.post(
        "/category-budget/entries",
        json={
            "category_id": cid,
            "entry_kind": "period",
            "year_value": 0,
            "amount": "150.00",
        },
    )
    assert r.status_code == 201, r.text
    rep = client.get("/category-budget/report?view=period").json()
    assert rep["view"] == "period"
    row = next(x for x in rep["rows"] if x["category_id"] == cid)
    assert float(row["planned"]) == 150.0


def test_envelope_budget_sheet_put_and_publish_expense(client: TestClient):
    env = client.post("/envelopes/", json={"name": "BudgetTestEnv"}).json()
    und = next(
        e for e in client.get("/envelopes/").json() if e.get("system_role") == "undistributed_income"
    )
    payload = {
        "incomes": [],
        "expenses": [
            {
                "name": "Leaf",
                "amount_monthly": "50.00",
                "envelope_id": env["id"],
                "planning_frequency": "monthly",
                "one_time_transfer_amount": "200.00",
                "sort_order": 0,
            },
        ],
    }
    res = client.put("/envelope-budget/sheet", json=payload)
    assert res.status_code == 200, res.text
    exp_row = res.json()["expenses"][0]
    assert float(exp_row["one_time_transfer_amount"]) == 200.0
    exp_id = exp_row["id"]
    today = str(datetime.date.today())
    pub = client.post(
        f"/envelope-budget/expenses/{exp_id}/publish",
        json={"source_envelope_id": und["id"], "since_date": today},
    )
    assert pub.status_code == 201, pub.text
    txs = client.get("/transactions/", params={"type": "envelope_transfer"}).json()["items"]
    assert any(float(t["amount"]) == 50.0 for t in txs)


def test_envelope_budget_unassigned_group_row_without_children_ok(client: TestClient):
    """Flat row with no amount/envelope is a group shell (e.g. new top-level group)."""
    res = client.put(
        "/envelope-budget/sheet",
        json={
            "incomes": [],
            "expenses": [
                {
                    "name": "New group",
                    "parent_index": None,
                    "planning_frequency": "monthly",
                    "sort_order": 0,
                },
            ],
        },
    )
    assert res.status_code == 200, res.text
    rows = res.json()["expenses"]
    assert len(rows) == 1
    assert rows[0]["name"] == "New group"
    assert rows[0]["envelope_id"] is None
    assert rows[0]["amount_monthly"] is None


def test_envelope_budget_parent_rejects_one_time_transfer(client: TestClient):
    env = client.post("/envelopes/", json={"name": "OttParentEnv"}).json()
    payload = {
        "incomes": [],
        "expenses": [
            {
                "name": "Group",
                "parent_index": None,
                "planning_frequency": "monthly",
                "sort_order": 0,
                "one_time_transfer_amount": "99",
            },
            {
                "name": "Leaf",
                "parent_index": 0,
                "amount_monthly": "10.00",
                "envelope_id": env["id"],
                "planning_frequency": "monthly",
                "sort_order": 1,
            },
        ],
    }
    res = client.put("/envelope-budget/sheet", json=payload)
    assert res.status_code == 400
    assert "one_time_transfer_amount" in res.json()["detail"]


def test_envelope_budget_income_once_stores_monthly_equivalent(client: TestClient):
    und = next(
        e for e in client.get("/envelopes/").json() if e.get("system_role") == "undistributed_income"
    )
    payload = {
        "incomes": [
            {
                "name": "Bonus",
                "envelope_id": und["id"],
                "sort_order": 0,
                "planning_frequency": "once",
                "amount": "1200",
            },
        ],
        "expenses": [],
    }
    res = client.put("/envelope-budget/sheet", json=payload)
    assert res.status_code == 200, res.text
    inc = res.json()["incomes"][0]
    assert float(inc["amount_monthly"]) == pytest.approx(100.0)
    assert float(inc["amount"]) == pytest.approx(1200.0)
    assert inc["planning_frequency"] == "once"
