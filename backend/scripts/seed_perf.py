"""
Performance seed script — rMoney backend.

Inserts a realistic large dataset into the database so that endpoint
response times can be measured under load.  Safe to re-run: existing
seed data is deleted first.

Usage (from backend/ directory with venv active):
    python scripts/seed_perf.py [--transactions N] [--db PATH]

Defaults:
    --transactions  5000   (creates 5 000 transactions spread over 3 years)
    --db            uses platformdirs AppData path, same as the running app

After seeding, start the backend normally and check:
    GET /dashboard/        — should respond in < 500 ms
    GET /transactions/?page=1&page_size=50 — should respond in < 100 ms
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

# Allow running from the backend/ dir without installing the package.
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, delete, text
from sqlalchemy.orm import Session

from database import Base
from schemas.envelope_usage_dot import DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON
from models.finance import (
    Account,
    Category,
    CategoryType,
    Envelope,
    Payee,
    Plan,
    PeriodType,
    PlanType,
    Recurrence,
    RecurrenceFrequency,
    Setting,
    Transaction,
    TransactionType,
)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed rMoney with performance test data")
    parser.add_argument("--transactions", type=int, default=5_000,
                        help="Number of transactions to create (default: 5000)")
    parser.add_argument("--db", type=str, default=None,
                        help="Path to SQLite DB file.  Defaults to platformdirs AppData location.")
    return parser.parse_args()


def resolve_db_path(path: str | None) -> Path:
    if path:
        return Path(path)
    try:
        from platformdirs import user_data_dir
        return Path(user_data_dir("rMoney")) / "rmoney.db"
    except ImportError:
        return Path("rmoney.db")


# ---------------------------------------------------------------------------
# Seed helpers
# ---------------------------------------------------------------------------


ACCOUNT_NAMES = ["Checking", "Savings", "Cash", "Credit Card"]
EXPENSE_CATS  = ["Groceries", "Transport", "Dining", "Utilities", "Entertainment", "Healthcare", "Shopping"]
INCOME_CATS   = ["Salary", "Freelance", "Dividends", "Other Income"]
ENVELOPE_NAMES = ["Food", "Transport", "Savings", "Fun", "Health"]
PAYEE_NAMES   = ["Supermarket", "Amazon", "Employer", "Coffee Shop", "Pharmacy",
                  "Gym", "Netflix", "Spotify", "Electric Co.", "Internet Provider"]

EXPENSE_AMOUNTS = [5, 12, 20, 45, 80, 120, 250, 500]
INCOME_AMOUNTS  = [1500, 2000, 2800, 3200, 500, 750]


def seed(session: Session, n_transactions: int) -> None:
    print("Clearing old seed data...")
    # Delete in reverse FK order
    for model in [Transaction, Plan, Recurrence, Payee, Category, Envelope, Account, Setting]:
        session.execute(delete(model))
    session.flush()

    # ── Settings ────────────────────────────────────────────────────────────
    session.add(Setting(
        locale="en-GB", base_currency="EUR",
        date_format="YYYY-MM-DD", theme="system",
        envelope_usage_dot_rules_json=DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON,
    ))
    session.flush()

    # ── Accounts ────────────────────────────────────────────────────────────
    accounts = [
        Account(name=name, account_type="bank", currency="EUR", is_active=True)
        for name in ACCOUNT_NAMES
    ]
    session.add_all(accounts)
    session.flush()

    # ── Categories ──────────────────────────────────────────────────────────
    expense_categories = [
        Category(name=name, type=CategoryType.expense) for name in EXPENSE_CATS
    ]
    income_categories = [
        Category(name=name, type=CategoryType.income) for name in INCOME_CATS
    ]
    all_categories = expense_categories + income_categories
    session.add_all(all_categories)
    session.flush()

    # ── Envelopes ───────────────────────────────────────────────────────────
    envelopes = [Envelope(name=name) for name in ENVELOPE_NAMES]
    session.add_all(envelopes)
    session.flush()

    # ── Payees ──────────────────────────────────────────────────────────────
    payees = [Payee(name=name) for name in PAYEE_NAMES]
    session.add_all(payees)
    session.flush()

    # ── Recurrences ─────────────────────────────────────────────────────────
    recurrences = [
        Recurrence(frequency=RecurrenceFrequency.monthly,
                   next_due_date=date.today() + timedelta(days=i * 7))
        for i in range(5)
    ]
    session.add_all(recurrences)
    session.flush()

    # ── Plans ───────────────────────────────────────────────────────────────
    plans = [
        Plan(name="Monthly Food Budget", plan_type=PlanType.recurring, period_type=PeriodType.month,
             amount=Decimal("400.00"), envelope_id=envelopes[0].id,
             category_id=expense_categories[0].id, start_date=date(2025, 1, 1)),
        Plan(name="Transport Budget", plan_type=PlanType.recurring, period_type=PeriodType.month,
             amount=Decimal("200.00"), envelope_id=envelopes[1].id,
             category_id=expense_categories[1].id, start_date=date(2025, 1, 1)),
    ]
    session.add_all(plans)
    session.flush()

    # ── Transactions ─────────────────────────────────────────────────────────
    print(f"Inserting {n_transactions:,} transactions...")
    start_date = date.today() - timedelta(days=3 * 365)
    batch_size = 500
    inserted = 0

    for batch_start in range(0, n_transactions, batch_size):
        batch = []
        for _ in range(min(batch_size, n_transactions - batch_start)):
            tx_date = start_date + timedelta(days=random.randint(0, 3 * 365))
            tx_type = random.choices(
                [TransactionType.expense, TransactionType.income],
                weights=[80, 20],
            )[0]

            if tx_type == TransactionType.expense:
                amount = Decimal(str(random.choice(EXPENSE_AMOUNTS)))
                category = random.choice(expense_categories)
                envelope = random.choice(envelopes)
            else:
                amount = Decimal(str(random.choice(INCOME_AMOUNTS)))
                category = random.choice(income_categories)
                envelope = None

            batch.append(Transaction(
                account_id=random.choice(accounts).id,
                date=tx_date,
                amount=amount,
                currency="EUR",
                type=tx_type,
                notes=f"Seed transaction #{batch_start + len(batch) + 1}",
                payee_id=random.choice(payees).id,
                category_id=category.id,
                envelope_id=envelope.id if envelope else None,
            ))

        session.add_all(batch)
        session.flush()
        inserted += len(batch)
        print(f"  … {inserted:,} / {n_transactions:,}", end="\r")

    session.commit()
    print(f"\nDone. Inserted {inserted:,} transactions.")


# ---------------------------------------------------------------------------
# Timing helper
# ---------------------------------------------------------------------------


def benchmark(session: Session) -> None:
    print("\nBenchmarking key queries (wall-clock time):")
    queries = {
        "SELECT * FROM transactions LIMIT 50":
            text("SELECT * FROM transactions ORDER BY date DESC LIMIT 50"),
        "COUNT all transactions":
            text("SELECT COUNT(*) FROM transactions"),
        "SUM balances per account":
            text("""
                SELECT account_id, SUM(CASE WHEN type='income' THEN amount ELSE -amount END)
                FROM transactions GROUP BY account_id
            """),
        "Monthly envelope spend":
            text("""
                SELECT envelope_id, SUM(amount)
                FROM transactions
                WHERE date >= date('now','start of month')
                GROUP BY envelope_id
            """),
    }
    for label, q in queries.items():
        t0 = time.perf_counter()
        session.execute(q).fetchall()
        elapsed_ms = (time.perf_counter() - t0) * 1000
        status = "OK " if elapsed_ms < 500 else "SLOW"
        print(f"  [{status}]  {elapsed_ms:6.1f} ms  --  {label}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


if __name__ == "__main__":
    args = parse_args()
    db_path = resolve_db_path(args.db)
    print(f"Database: {db_path}")

    if not db_path.exists():
        print("Database does not exist yet — creating it.")
        db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        seed(session, args.transactions)
        benchmark(session)
