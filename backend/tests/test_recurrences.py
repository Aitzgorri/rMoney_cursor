from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models.finance import Recurrence, RecurrenceFrequency


def test_create_and_get_recurrence(client: TestClient):
    res = client.post("/recurrences/", json={
        "frequency": "monthly", "next_due_date": "2025-02-01"
    })
    assert res.status_code == 201
    assert res.json()["frequency"] == "monthly"
    rid = res.json()["id"]
    assert client.get(f"/recurrences/{rid}").status_code == 200


def test_list_recurrences(client: TestClient):
    client.post("/recurrences/", json={"frequency": "weekly", "next_due_date": "2025-01-07"})
    client.post("/recurrences/", json={"frequency": "yearly", "next_due_date": "2025-12-31"})
    res = client.get("/recurrences/")
    assert len(res.json()) == 2


def test_create_recurrence_auto_template_when_account_exists(client: TestClient):
    client.post(
        "/accounts/",
        json={"name": "CHK", "account_type": "bank", "currency": "EUR", "is_active": True},
    )
    rec = client.post(
        "/recurrences/",
        json={"frequency": "monthly", "next_due_date": "2025-03-15"},
    ).json()
    assert rec["sample_transaction"] is not None
    assert rec["sample_transaction"]["type"] == "expense"
    assert rec["sample_transaction"]["amount"] == "0.000000"
    assert "Recurring template" in (rec["sample_transaction"]["notes"] or "")


def test_list_recurrences_backfills_template_for_orphan_recurrence(
    client: TestClient, db: Session
):
    client.post(
        "/accounts/",
        json={"name": "CHK", "account_type": "bank", "currency": "EUR", "is_active": True},
    )
    db.add(
        Recurrence(
            frequency=RecurrenceFrequency.monthly,
            next_due_date=date(2025, 3, 15),
        )
    )
    db.commit()

    rows = client.get("/recurrences/").json()
    assert len(rows) == 1
    assert rows[0]["sample_transaction"] is not None
    assert rows[0]["sample_transaction"]["type"] == "expense"


def test_list_recurrences_includes_sample_transaction(client: TestClient):
    acc = client.post("/accounts/", json={
        "name": "CHK", "account_type": "bank", "currency": "EUR", "is_active": True,
    }).json()
    rec = client.post("/recurrences/", json={
        "frequency": "monthly", "next_due_date": "2025-03-01",
    }).json()
    rid = rec["id"]
    client.post("/transactions/", json={
        "account_id": acc["id"],
        "date": "2025-03-01",
        "amount": "42.50",
        "currency": "EUR",
        "type": "expense",
        "notes": "Rent sample",
        "recurrence_id": rid,
    })
    rows = client.get("/recurrences/").json()
    row = next(x for x in rows if x["id"] == rid)
    assert row["sample_transaction"] is not None
    assert row["sample_transaction"]["type"] == "expense"
    assert row["sample_transaction"]["amount"] == "42.500000"
    assert row["sample_transaction"]["notes"] == "Rent sample"


def test_update_recurrence(client: TestClient):
    r = client.post("/recurrences/", json={
        "frequency": "daily", "next_due_date": "2025-01-01"
    })
    rid = r.json()["id"]
    res = client.patch(f"/recurrences/{rid}", json={"frequency": "weekly"})
    assert res.json()["frequency"] == "weekly"


def test_delete_recurrence(client: TestClient):
    r = client.post("/recurrences/", json={"frequency": "monthly", "next_due_date": "2025-03-01"})
    rid = r.json()["id"]
    assert client.delete(f"/recurrences/{rid}").status_code == 204
    assert client.get(f"/recurrences/{rid}").status_code == 404


def test_get_nonexistent_recurrence_returns_404(client: TestClient):
    assert client.get("/recurrences/99999").status_code == 404
