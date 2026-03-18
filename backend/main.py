"""
rMoney MVP backend — FastAPI application entry point.

Endpoints:
  GET  /accounts       — list all accounts
  GET  /transactions   — list all transactions, newest first
  POST /transactions   — add a new transaction
"""

from datetime import date
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, condecimal

from database import (
    Account,
    Transaction,
    TransactionType,
    create_tables,
    get_session,
    seed_default_account,
)

app = FastAPI(title="rMoney MVP", version="0.1.0")

# Allow the frontend dev server and Tauri to reach the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    """Initialise database tables and seed default data on first run."""
    create_tables()
    seed_default_account()


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class AccountOut(BaseModel):
    id: int
    name: str
    currency: str

    model_config = {"from_attributes": True}


class TransactionIn(BaseModel):
    account_id: int
    date: date
    amount: Decimal
    type: TransactionType
    description: str = ""


class TransactionOut(BaseModel):
    id: int
    account_id: int
    date: date
    amount: Decimal
    type: TransactionType
    description: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/accounts", response_model=list[AccountOut])
def list_accounts():
    """Return all accounts."""
    with get_session() as session:
        return session.query(Account).all()


@app.get("/transactions", response_model=list[TransactionOut])
def list_transactions():
    """Return all transactions, newest first."""
    with get_session() as session:
        return (
            session.query(Transaction)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .all()
        )


@app.post("/transactions", response_model=TransactionOut, status_code=201)
def add_transaction(data: TransactionIn):
    """Add a new income or expense transaction."""
    with get_session() as session:
        account = session.get(Account, data.account_id)
        if account is None:
            raise HTTPException(status_code=404, detail="Account not found")

        tx = Transaction(
            account_id=data.account_id,
            date=data.date,
            amount=data.amount,
            type=data.type,
            description=data.description,
        )
        session.add(tx)
        session.commit()
        session.refresh(tx)
        return tx


if __name__ == "__main__":
    import uvicorn
    # Pass the app object directly so this works both in development
    # and when frozen into a single .exe by PyInstaller.
    uvicorn.run(app, host="127.0.0.1", port=8000)
