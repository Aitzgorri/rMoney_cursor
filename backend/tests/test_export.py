"""Tests for export endpoints."""

import io
import json
from datetime import date
from decimal import Decimal


def _create_account(client, name="Test Bank", currency="EUR"):
    r = client.post("/accounts/", json={"name": name, "currency": currency})
    assert r.status_code == 201
    return r.json()["id"]


def _create_tx(client, account_id, amount="100.00", tx_type="income", tx_date="2024-03-01"):
    r = client.post(
        "/transactions/",
        json={
            "account_id": account_id,
            "date": tx_date,
            "amount": amount,
            "currency": "EUR",
            "type": tx_type,
        },
    )
    assert r.status_code == 201
    return r.json()["id"]


class TestExportCsv:
    def test_csv_returns_all_transactions(self, client):
        acc_id = _create_account(client)
        _create_tx(client, acc_id, "50.00", "expense")
        _create_tx(client, acc_id, "200.00", "income")

        r = client.get("/export/transactions.csv")
        assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"]
        text = r.text
        assert "id" in text          # header row present
        assert "50" in text
        assert "200" in text

    def test_csv_content_disposition_header(self, client):
        r = client.get("/export/transactions.csv")
        assert r.status_code == 200
        cd = r.headers.get("content-disposition", "")
        assert "attachment" in cd
        assert ".csv" in cd

    def test_csv_filter_by_account(self, client):
        acc1 = _create_account(client, "Bank A")
        acc2 = _create_account(client, "Bank B")
        _create_tx(client, acc1, "10.00", "expense")
        _create_tx(client, acc2, "20.00", "income")

        r = client.get(f"/export/transactions.csv?account_id={acc1}")
        assert r.status_code == 200
        # acc1 transaction amount is present; acc2 amount must not appear
        assert "10" in r.text
        assert "20.0" not in r.text


class TestExportJson:
    def test_json_returns_list(self, client):
        acc_id = _create_account(client, "JsonBank")
        _create_tx(client, acc_id, "75.50", "income")

        r = client.get("/export/transactions.json")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        amounts = [row["amount"] for row in data]
        assert any("75" in a for a in amounts)

    def test_json_filter_by_date_range(self, client):
        acc_id = _create_account(client, "DateBank")
        _create_tx(client, acc_id, "1.00", "expense", "2023-01-15")
        _create_tx(client, acc_id, "2.00", "expense", "2024-06-10")

        r = client.get(
            "/export/transactions.json?date_from=2024-01-01&date_to=2024-12-31"
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data) >= 1
        assert all(d["date"] >= "2024-01-01" for d in data)
