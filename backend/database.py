"""
Database engine, session factory, and ORM models for the rMoney MVP.

Two tables only:
  - accounts: id, name, currency
  - transactions: id, account_id, date, amount, type, description
"""

from datetime import date as DateType
from decimal import Decimal
from enum import Enum as PyEnum
from pathlib import Path

from sqlalchemy import (
    Date,
    Enum,
    ForeignKey,
    Numeric,
    String,
    create_engine,
    event,
    text,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

# Database file lives next to this file during development.
# In later phases this path will be read from config.toml.
DB_PATH = Path(__file__).parent / "rmoney.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _enable_wal(dbapi_conn, _):
    """Enable WAL mode for safe concurrent reads and writes."""
    dbapi_conn.execute("PRAGMA journal_mode=WAL")


SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class TransactionType(str, PyEnum):
    income = "income"
    expense = "expense"


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    date: Mapped[DateType] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType), nullable=False
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    account: Mapped["Account"] = relationship(back_populates="transactions")


def create_tables() -> None:
    """Create all tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def seed_default_account() -> None:
    """Insert the default bank account on first run if no accounts exist."""
    with SessionLocal() as session:
        if session.query(Account).count() == 0:
            session.add(Account(name="My Bank Account", currency="EUR"))
            session.commit()


def get_session() -> Session:
    """Return a new database session (caller is responsible for closing it)."""
    return SessionLocal()
