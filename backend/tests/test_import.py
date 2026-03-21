"""Tests for import preview and confirm endpoints."""

import io
import json


def _create_account(client, name="Import Bank", currency="EUR"):
    r = client.post("/accounts/", json={"name": name, "currency": currency})
    assert r.status_code == 201
    return r.json()["id"]


def _csv_mapping(account_id: int, **overrides) -> str:
    mapping = {
        "account_id": account_id,
        "date_col": "Date",
        "amount_col": "Amount",
        "date_format": "%Y-%m-%d",
        "currency": "EUR",
    }
    mapping.update(overrides)
    return json.dumps(mapping)


SIMPLE_CSV = b"Date,Amount,Description\n2024-01-10,-50.00,Groceries\n2024-01-11,1500.00,Salary\n"
SIMPLE_CSV_WITH_TYPE = b"Date,Amount,Type,Notes\n2024-02-01,50.00,expense,Gas\n2024-02-02,1000.00,income,Bonus\n"
INVALID_ROWS_CSV = b"Date,Amount\n2024-01-01,abc\n2024-01-02,\n2024-01-03,100.00\n"
ZERO_AMOUNT_CSV = b"Date,Amount\n2024-01-01,0.00\n"


class TestCsvPreview:
    def test_simple_csv_parsed_correctly(self, client):
        acc_id = _create_account(client)
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id, description_col="Description")},
            files={"file": ("test.csv", SIMPLE_CSV, "text/csv")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_total"] == 2
        assert preview["rows_valid"] == 2
        assert preview["rows_invalid"] == 0
        assert preview["rows_duplicate"] == 0

    def test_negative_amount_becomes_expense(self, client):
        acc_id = _create_account(client, "Neg Bank")
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id)},
            files={"file": ("test.csv", SIMPLE_CSV, "text/csv")},
        )
        assert r.status_code == 200
        txs = r.json()["valid"]
        types = {t["type"] for t in txs}
        assert "expense" in types
        assert "income" in types

    def test_type_column_respected(self, client):
        acc_id = _create_account(client, "Type Bank")
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id, type_col="Type", income_value="income")},
            files={"file": ("test.csv", SIMPLE_CSV_WITH_TYPE, "text/csv")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_valid"] == 2
        assert preview["rows_invalid"] == 0

    def test_invalid_amount_produces_error(self, client):
        acc_id = _create_account(client, "Err Bank")
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id)},
            files={"file": ("test.csv", INVALID_ROWS_CSV, "text/csv")},
        )
        assert r.status_code == 200
        preview = r.json()
        # Row 1 (abc) and row 2 (empty) are invalid; row 3 is valid
        assert preview["rows_invalid"] >= 2
        assert preview["rows_valid"] >= 1

    def test_zero_amount_is_invalid(self, client):
        acc_id = _create_account(client, "Zero Bank")
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id)},
            files={"file": ("test.csv", ZERO_AMOUNT_CSV, "text/csv")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_invalid"] == 1
        assert preview["rows_valid"] == 0

    def test_bad_mapping_json_returns_422(self, client):
        acc_id = _create_account(client, "Bad Map Bank")
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": "this is not json"},
            files={"file": ("test.csv", SIMPLE_CSV, "text/csv")},
        )
        assert r.status_code == 422

    def test_duplicate_detection(self, client):
        acc_id = _create_account(client, "Dup Bank")
        # Insert one transaction that matches what CSV will contain
        client.post(
            "/transactions/",
            json={
                "account_id": acc_id,
                "date": "2024-01-10",
                "amount": "50.00",
                "currency": "EUR",
                "type": "expense",
            },
        )

        csv = b"Date,Amount\n2024-01-10,-50.00\n2024-01-11,-99.00\n"
        r = client.post(
            "/import/transactions/csv/preview",
            data={"mapping": _csv_mapping(acc_id)},
            files={"file": ("test.csv", csv, "text/csv")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_duplicate"] == 1
        assert preview["rows_valid"] == 1


class TestConfirm:
    def test_confirm_inserts_transactions(self, client):
        acc_id = _create_account(client, "Confirm Bank")
        payload = {
            "transactions": [
                {
                    "account_id": acc_id,
                    "date": "2024-05-01",
                    "amount": "250.00",
                    "currency": "EUR",
                    "type": "income",
                },
                {
                    "account_id": acc_id,
                    "date": "2024-05-02",
                    "amount": "30.00",
                    "currency": "EUR",
                    "type": "expense",
                },
            ]
        }
        r = client.post("/import/transactions/confirm", json=payload)
        assert r.status_code == 201
        result = r.json()
        assert result["inserted"] == 2
        assert result["skipped_duplicates"] == 0

    def test_confirm_skips_duplicates(self, client):
        acc_id = _create_account(client, "Skip Dup Bank")
        tx_data = {
            "account_id": acc_id,
            "date": "2024-06-01",
            "amount": "100.00",
            "currency": "EUR",
            "type": "income",
        }
        # Insert once
        r = client.post("/transactions/", json=tx_data)
        assert r.status_code == 201

        # Confirm import with same transaction
        r = client.post("/import/transactions/confirm", json={"transactions": [tx_data]})
        assert r.status_code == 201
        result = r.json()
        assert result["inserted"] == 0
        assert result["skipped_duplicates"] == 1

    def test_confirm_empty_list(self, client):
        r = client.post("/import/transactions/confirm", json={"transactions": []})
        assert r.status_code == 201
        result = r.json()
        assert result["inserted"] == 0


class TestJsonImport:
    def test_json_preview(self, client):
        acc_id = _create_account(client, "JSON Import Bank")
        payload = json.dumps([
            {"account_id": acc_id, "date": "2024-07-01", "amount": "55.00", "currency": "EUR", "type": "expense"},
        ]).encode()
        r = client.post(
            "/import/transactions/json/preview",
            files={"file": ("data.json", payload, "application/json")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_valid"] == 1

    def test_json_preview_invalid_json(self, client):
        r = client.post(
            "/import/transactions/json/preview",
            files={"file": ("data.json", b"not json", "application/json")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_invalid"] >= 1

    def test_json_preview_not_array(self, client):
        r = client.post(
            "/import/transactions/json/preview",
            files={"file": ("data.json", b'{"key": "value"}', "application/json")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_invalid"] >= 1

    def test_json_account_id_override(self, client):
        acc_id = _create_account(client, "Override Bank")
        payload = json.dumps([
            {"account_id": 9999, "date": "2024-08-01", "amount": "10.00", "currency": "EUR", "type": "income"},
        ]).encode()
        r = client.post(
            "/import/transactions/json/preview",
            data={"account_id": acc_id},
            files={"file": ("data.json", payload, "application/json")},
        )
        assert r.status_code == 200
        preview = r.json()
        assert preview["rows_valid"] == 1
        assert preview["valid"][0]["account_id"] == acc_id


class TestRoundTrip:
    def test_export_then_import_json(self, client):
        acc_id = _create_account(client, "Roundtrip Bank")
        # Create some transactions
        for amt, tx_type in [("100.00", "income"), ("45.00", "expense"), ("200.00", "income")]:
            client.post(
                "/transactions/",
                json={"account_id": acc_id, "date": "2024-09-01", "amount": amt, "currency": "EUR", "type": tx_type},
            )

        # Export as JSON
        export_r = client.get(f"/export/transactions.json?account_id={acc_id}")
        assert export_r.status_code == 200
        exported = export_r.json()

        # Preview import of exported data into a second account
        acc2 = _create_account(client, "Roundtrip Bank 2")
        remapped = [dict(row, account_id=acc2) for row in exported]

        import_r = client.post(
            "/import/transactions/json/preview",
            files={"file": ("data.json", json.dumps(remapped).encode(), "application/json")},
        )
        assert import_r.status_code == 200
        preview = import_r.json()
        assert preview["rows_valid"] == 3
        assert preview["rows_invalid"] == 0
