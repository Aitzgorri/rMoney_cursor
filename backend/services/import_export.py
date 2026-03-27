"""
Core import / export logic.

Import flow:
  1. parse_csv / parse_ofx / parse_json  → list[TransactionCreate]
  2. build_preview(candidates, db)       → ImportPreviewOut
  3. confirm_import(transactions, db)    → ImportResultOut

Export flow:
  transactions_to_csv / transactions_to_json  → str / list[dict]
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

import structlog

from models.finance import Transaction, TransactionType
from services.default_envelopes import resolve_transaction_envelope_id
from services.envelope_balance import validate_envelope_transfer
from schemas.import_export import (
    CsvColumnMapping,
    ImportConfirmIn,
    ImportPreviewOut,
    ImportResultOut,
    ImportRowError,
)
from schemas.transactions import TransactionCreate, TransactionOut

log = structlog.get_logger()


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------


def is_duplicate(tx: TransactionCreate, db) -> bool:
    """Return True if an identical transaction already exists in the database."""
    q = db.query(Transaction).filter(
        Transaction.date == tx.date,
        Transaction.amount == tx.amount,
        Transaction.type == tx.type,
        Transaction.currency == tx.currency,
    )
    if tx.account_id is None:
        q = q.filter(Transaction.account_id.is_(None))
    else:
        q = q.filter(Transaction.account_id == tx.account_id)
    if tx.type == TransactionType.transfer:
        q = q.filter(Transaction.counterparty_account_id == tx.counterparty_account_id)
    elif tx.type == TransactionType.envelope_transfer:
        q = q.filter(
            Transaction.source_envelope_id == tx.source_envelope_id,
            Transaction.envelope_id == tx.envelope_id,
            Transaction.counterparty_account_id.is_(None),
        )
    else:
        q = q.filter(
            Transaction.counterparty_account_id.is_(None),
            Transaction.source_envelope_id.is_(None),
        )
    return q.first() is not None


# ---------------------------------------------------------------------------
# Build preview
# ---------------------------------------------------------------------------


def build_preview(
    candidates: list[tuple[int, TransactionCreate | None, str | None]],
    db,
) -> ImportPreviewOut:
    """
    candidates: list of (row_index, TransactionCreate | None, error_message | None)
    """
    valid: list[TransactionCreate] = []
    duplicate_indices: list[int] = []
    errors: list[ImportRowError] = []

    for row_idx, tx, error in candidates:
        if error:
            errors.append(ImportRowError(row=row_idx, message=error))
            continue
        if tx is None:
            continue
        if is_duplicate(tx, db):
            duplicate_indices.append(row_idx)
        else:
            valid.append(tx)

    return ImportPreviewOut(
        rows_total=len(candidates),
        rows_valid=len(valid),
        rows_duplicate=len(duplicate_indices),
        rows_invalid=len(errors),
        valid=valid,
        duplicate_indices=duplicate_indices,
        errors=errors,
    )


# ---------------------------------------------------------------------------
# CSV parsing
# ---------------------------------------------------------------------------


def parse_csv(
    content: bytes,
    mapping: CsvColumnMapping,
) -> list[tuple[int, TransactionCreate | None, str | None]]:
    """Parse CSV bytes into (row_index, TransactionCreate | None, error | None)."""
    text = content.decode("utf-8-sig")  # strips BOM if present
    reader = csv.DictReader(io.StringIO(text))
    results: list[tuple[int, TransactionCreate | None, str | None]] = []

    for row_idx, row in enumerate(reader, start=2):  # row 1 = header
        try:
            raw_date = row.get(mapping.date_col, "").strip()
            raw_amount = row.get(mapping.amount_col, "").strip().replace(",", ".")

            if not raw_date:
                raise ValueError(f"missing value in column '{mapping.date_col}'")
            if not raw_amount:
                raise ValueError(f"missing value in column '{mapping.amount_col}'")

            tx_date = date.fromisoformat(raw_date) if mapping.date_format == "%Y-%m-%d" else \
                __import__("datetime").datetime.strptime(raw_date, mapping.date_format).date()

            try:
                amount = Decimal(raw_amount)
            except InvalidOperation:
                raise ValueError(f"cannot parse amount '{raw_amount}' as a number")

            # Determine transaction type
            if mapping.type_col:
                raw_type = row.get(mapping.type_col, "").strip()
                tx_type = "income" if raw_type == mapping.income_value else "expense"
                amount = abs(amount)
            else:
                tx_type = "income" if amount > 0 else "expense"
                amount = abs(amount)

            if amount == 0:
                raise ValueError("amount is zero")

            description = None
            if mapping.description_col:
                description = row.get(mapping.description_col, "").strip() or None

            payee_name = None
            if mapping.payee_col:
                payee_name = row.get(mapping.payee_col, "").strip() or None

            notes = None
            if mapping.notes_col:
                notes = row.get(mapping.notes_col, "").strip() or None

            # Combine description into notes if no notes column
            if description and not notes:
                notes = description

            tx = TransactionCreate(
                account_id=mapping.account_id,
                date=tx_date,
                amount=amount,
                currency=mapping.currency,
                type=tx_type,
                notes=notes,
            )
            results.append((row_idx, tx, None))

        except Exception as exc:
            results.append((row_idx, None, str(exc)))

    return results


# ---------------------------------------------------------------------------
# OFX / QFX parsing
# ---------------------------------------------------------------------------


def parse_ofx(content: bytes, account_id: int, currency: str = "EUR") -> list[tuple[int, TransactionCreate | None, str | None]]:
    """Parse OFX/QFX bytes into (row_index, TransactionCreate | None, error | None)."""
    try:
        from ofxparse import OfxParser
    except ImportError:
        return [(0, None, "ofxparse library is not installed")]

    results: list[tuple[int, TransactionCreate | None, str | None]] = []

    try:
        ofx = OfxParser.parse(io.BytesIO(content))
    except Exception as exc:
        return [(0, None, f"failed to parse OFX file: {exc}")]

    accounts = [ofx.account] if hasattr(ofx, "account") and ofx.account else []
    if hasattr(ofx, "accounts"):
        accounts = ofx.accounts

    row_idx = 1
    for acct in accounts:
        for tx in acct.statement.transactions:
            try:
                amount = Decimal(str(tx.amount))
                tx_type = "income" if amount > 0 else "expense"
                amount = abs(amount)

                if amount == 0:
                    raise ValueError("zero-amount transaction")

                notes = getattr(tx, "memo", None) or getattr(tx, "id", None)
                tx_date = tx.date.date() if hasattr(tx.date, "date") else tx.date

                transaction = TransactionCreate(
                    account_id=account_id,
                    date=tx_date,
                    amount=amount,
                    currency=currency,
                    type=tx_type,
                    notes=str(notes) if notes else None,
                )
                results.append((row_idx, transaction, None))
            except Exception as exc:
                results.append((row_idx, None, str(exc)))
            row_idx += 1

    return results


# ---------------------------------------------------------------------------
# JSON parsing
# ---------------------------------------------------------------------------


def parse_json(content: bytes, account_id_override: int | None = None) -> list[tuple[int, TransactionCreate | None, str | None]]:
    """Parse a JSON array of transaction objects."""
    try:
        raw = json.loads(content.decode("utf-8"))
    except Exception as exc:
        return [(0, None, f"invalid JSON: {exc}")]

    if not isinstance(raw, list):
        return [(0, None, "JSON must be an array of transaction objects")]

    results: list[tuple[int, TransactionCreate | None, str | None]] = []
    for row_idx, item in enumerate(raw, start=1):
        try:
            if account_id_override is not None and item.get("type") != "envelope_transfer":
                item["account_id"] = account_id_override
            tx = TransactionCreate.model_validate(item)
            results.append((row_idx, tx, None))
        except Exception as exc:
            results.append((row_idx, None, str(exc)))

    return results


# ---------------------------------------------------------------------------
# Confirm import
# ---------------------------------------------------------------------------


def confirm_import(transactions: list[TransactionCreate], db) -> ImportResultOut:
    """Insert transactions, silently skipping exact duplicates."""
    inserted = 0
    skipped = 0

    for tx in transactions:
        if is_duplicate(tx, db):
            skipped += 1
            continue
        row = tx.model_dump()
        if tx.type == TransactionType.envelope_transfer:
            assert tx.source_envelope_id is not None and tx.envelope_id is not None
            validate_envelope_transfer(
                db,
                source_envelope_id=tx.source_envelope_id,
                envelope_id=tx.envelope_id,
            )
        else:
            row["envelope_id"] = resolve_transaction_envelope_id(
                db, tx.type, row.get("envelope_id")
            )
        db.add(Transaction(**row))
        inserted += 1

    if inserted:
        db.commit()
        log.info("import_completed", inserted=inserted, skipped=skipped)

    return ImportResultOut(inserted=inserted, skipped_duplicates=skipped)


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------

_EXPORT_FIELDS = [
    "id", "date", "amount", "currency", "type",
    "account_id", "category_id", "envelope_id", "source_envelope_id", "payee_id",
    "counterparty_account_id",
    "notes", "recurrence_id", "created_at",
]

# Fields that TransactionCreate accepts — used for JSON round-trip import
_IMPORT_FIELDS = {
    "account_id", "date", "amount", "currency", "type",
    "category_id", "envelope_id", "source_envelope_id", "payee_id", "notes", "recurrence_id",
    "counterparty_account_id",
}


def _serialize_field(value) -> str:
    """Convert an ORM field value to a plain string suitable for CSV/JSON export."""
    if value is None:
        return ""
    if hasattr(value, "value"):  # SQLAlchemy / Python Enum
        return value.value
    if hasattr(value, "isoformat"):  # date / datetime
        return value.isoformat()
    return str(value)


def transactions_to_csv(transactions: list[Transaction]) -> str:
    """Serialise a list of Transaction ORM objects to a CSV string."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_EXPORT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for tx in transactions:
        writer.writerow({f: _serialize_field(getattr(tx, f, None)) for f in _EXPORT_FIELDS})
    return buf.getvalue()


def transactions_to_json(transactions: list[Transaction]) -> list[dict]:
    """
    Serialise a list of Transaction ORM objects to JSON-serialisable dicts.

    Only the fields accepted by TransactionCreate are included so that the
    output can be fed back into the JSON import endpoint without modification.
    """
    result = []
    for tx in transactions:
        row: dict = {}
        for f in _EXPORT_FIELDS:
            if f not in _IMPORT_FIELDS:
                continue
            val = getattr(tx, f, None)
            if val is None:
                row[f] = None
            elif hasattr(val, "value"):  # Enum
                row[f] = val.value
            elif hasattr(val, "isoformat"):  # date / datetime
                row[f] = val.isoformat()
            else:
                row[f] = val
        result.append(row)
    return result
