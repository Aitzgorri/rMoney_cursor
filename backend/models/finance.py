"""
Finance ORM models: settings, accounts, payees, categories, envelopes,
recurrences, transactions, plans.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base
from models._base import TimestampMixin
from schemas.envelope_usage_dot import DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class TransactionType(str, PyEnum):
    income = "income"
    expense = "expense"
    transfer = "transfer"
    #: Reallocate envelope funds; does not affect bank account balance.
    envelope_transfer = "envelope_transfer"


class PlanType(str, PyEnum):
    recurring = "recurring"
    one_off = "one_off"


class PeriodType(str, PyEnum):
    week = "week"
    month = "month"
    quarter = "quarter"
    year = "year"


class RecurrenceFrequency(str, PyEnum):
    daily = "daily"
    weekly = "weekly"
    monthly = "monthly"
    yearly = "yearly"


class CategoryType(str, PyEnum):
    income = "income"
    expense = "expense"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Setting(TimestampMixin, Base):
    """Singleton table for user-level preferences."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
    locale: Mapped[str] = mapped_column(String(20), nullable=False, default="en-GB")
    date_format: Mapped[str] = mapped_column(String(30), nullable=False, default="YYYY-MM-DD")
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="system")
    #: First day of each planning period (1–31; clamped in shorter months). Default 1 = calendar month.
    planning_period_start_day: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )
    #: JSON: envelope usage dot rules (bands by max_percent, catch-all last). See schemas.envelope_usage_dot.
    envelope_usage_dot_rules_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON,
    )


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_type: Mapped[str] = mapped_column(String(30), nullable=False, default="bank")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
    description: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="account",
        foreign_keys="Transaction.account_id",
        cascade="all, delete-orphan",
    )


class Payee(TimestampMixin, Base):
    __tablename__ = "payees"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    transactions: Mapped[list[Transaction]] = relationship(back_populates="payee")


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        Index(
            "ix_categories_name_type_root",
            "name",
            "type",
            unique=True,
            sqlite_where=text("parent_id IS NULL"),
        ),
        Index(
            "ix_categories_parent_name",
            "parent_id",
            "name",
            unique=True,
            sqlite_where=text("parent_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[CategoryType] = mapped_column(
        Enum(CategoryType), nullable=False, default=CategoryType.expense
    )
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=True
    )

    parent: Mapped[Category | None] = relationship(
        remote_side=[id],
        back_populates="children",
    )
    children: Mapped[list[Category]] = relationship(back_populates="parent")

    transactions: Mapped[list[Transaction]] = relationship(back_populates="category")
    plans: Mapped[list[Plan]] = relationship(back_populates="category")
    budget_entries: Mapped[list["CategoryBudgetEntry"]] = relationship(
        back_populates="category",
        cascade="all, delete-orphan",
    )


class Envelope(TimestampMixin, Base):
    """Budget envelope — named grouping for tracking spending against a plan."""

    __tablename__ = "envelopes"
    __table_args__ = (
        Index(
            "ix_envelopes_name_root",
            "name",
            unique=True,
            sqlite_where=text("parent_id IS NULL"),
        ),
        Index(
            "ix_envelopes_parent_child_name",
            "parent_id",
            "name",
            unique=True,
            sqlite_where=text("parent_id IS NOT NULL"),
        ),
        Index(
            "ix_envelopes_system_role",
            "system_role",
            unique=True,
            sqlite_where=text("system_role IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelopes.id", ondelete="RESTRICT"), nullable=True
    )
    #: Reserved roles: ``undistributed_income``, ``general_expenses`` — user envelopes use ``None``.
    system_role: Mapped[str | None] = mapped_column(String(40), nullable=True)

    parent: Mapped[Envelope | None] = relationship(
        remote_side=[id],
        back_populates="children",
    )
    children: Mapped[list[Envelope]] = relationship(back_populates="parent")

    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="envelope",
        foreign_keys="Transaction.envelope_id",
    )
    plans: Mapped[list[Plan]] = relationship(back_populates="envelope")
    budget_incomes: Mapped[list["EnvelopeBudgetIncome"]] = relationship(
        back_populates="envelope",
        foreign_keys="EnvelopeBudgetIncome.envelope_id",
    )
    budget_expenses: Mapped[list["EnvelopeBudgetExpense"]] = relationship(
        back_populates="envelope",
        foreign_keys="EnvelopeBudgetExpense.envelope_id",
    )


class Recurrence(TimestampMixin, Base):
    """Template for a recurring transaction."""

    __tablename__ = "recurrences"

    id: Mapped[int] = mapped_column(primary_key=True)
    frequency: Mapped[RecurrenceFrequency] = mapped_column(
        Enum(RecurrenceFrequency), nullable=False
    )
    next_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)

    transactions: Mapped[list[Transaction]] = relationship(back_populates="recurrence")


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Null for ``envelope_transfer`` (envelope-only move; no bank account).
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType), nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    envelope_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelopes.id", ondelete="SET NULL")
    )
    #: Source envelope when ``type`` is ``envelope_transfer`` (destination is ``envelope_id``).
    source_envelope_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelopes.id", ondelete="SET NULL")
    )
    payee_id: Mapped[int | None] = mapped_column(
        ForeignKey("payees.id", ondelete="SET NULL")
    )
    #: Destination account when ``type`` is ``transfer`` (money leaves ``account_id``, arrives here).
    counterparty_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(1000))
    recurrence_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurrences.id", ondelete="SET NULL")
    )

    account: Mapped[Account | None] = relationship(
        back_populates="transactions",
        foreign_keys=[account_id],
    )
    counterparty_account: Mapped[Account | None] = relationship(
        foreign_keys=[counterparty_account_id],
    )
    category: Mapped[Category | None] = relationship(back_populates="transactions")
    envelope: Mapped[Envelope | None] = relationship(
        back_populates="transactions",
        foreign_keys=[envelope_id],
    )
    source_envelope: Mapped[Envelope | None] = relationship(
        foreign_keys=[source_envelope_id],
    )
    payee: Mapped[Payee | None] = relationship(back_populates="transactions")
    recurrence: Mapped[Recurrence | None] = relationship(back_populates="transactions")


class Plan(TimestampMixin, Base):
    """Budget plan — either recurring (repeats each period) or one-off."""

    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    envelope_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelopes.id", ondelete="SET NULL")
    )
    plan_type: Mapped[PlanType] = mapped_column(Enum(PlanType), nullable=False)
    period_type: Mapped[PeriodType] = mapped_column(Enum(PeriodType), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)

    category: Mapped[Category | None] = relationship(back_populates="plans")
    envelope: Mapped[Envelope | None] = relationship(back_populates="plans")


class CategoryBudgetEntry(TimestampMixin, Base):
    """Planned amount per category: rolling planning period (``period``) or calendar year."""

    __tablename__ = "category_budget_entries"
    __table_args__ = (
        UniqueConstraint(
            "category_id",
            "entry_kind",
            "year_value",
            name="uq_category_budget_cat_kind_year",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=False
    )
    #: ``period`` = template for user planning period; ``year`` = ``year_value`` calendar year.
    entry_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    #: 0 when ``entry_kind == 'period'``; else 2000–9999 calendar year.
    year_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)

    category: Mapped[Category] = relationship(back_populates="budget_entries")


class EnvelopeBudgetIncome(TimestampMixin, Base):
    """Envelope worksheet income line (amounts stored as monthly equivalent)."""

    __tablename__ = "envelope_budget_incomes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: User-facing cadence: ``monthly`` | ``quarterly`` | ``yearly`` | ``once`` (annual lump).
    planning_frequency: Mapped[str] = mapped_column(String(20), nullable=False, default="monthly")
    amount_monthly: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    envelope_id: Mapped[int] = mapped_column(
        ForeignKey("envelopes.id", ondelete="RESTRICT"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recurrence_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurrences.id", ondelete="SET NULL")
    )
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL")
    )

    envelope: Mapped[Envelope] = relationship(
        back_populates="budget_incomes",
        foreign_keys=[envelope_id],
    )
    recurrence: Mapped[Recurrence | None] = relationship()
    account: Mapped[Account | None] = relationship()


class EnvelopeBudgetExpense(TimestampMixin, Base):
    """Envelope worksheet expense tree; leaves carry ``amount_monthly`` and ``envelope_id``."""

    __tablename__ = "envelope_budget_expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelope_budget_expenses.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    amount_monthly: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    #: monthly | quarterly | yearly — UI aid; persisted transfers are monthly.
    planning_frequency: Mapped[str] = mapped_column(
        String(20), nullable=False, default="monthly"
    )
    envelope_id: Mapped[int | None] = mapped_column(
        ForeignKey("envelopes.id", ondelete="RESTRICT")
    )
    #: Optional lump transfer (base currency) planned once for this leaf line; parents leave null.
    one_time_transfer_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recurrence_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurrences.id", ondelete="SET NULL")
    )

    parent: Mapped[EnvelopeBudgetExpense | None] = relationship(
        remote_side="EnvelopeBudgetExpense.id",
        back_populates="children",
        foreign_keys=[parent_id],
    )
    children: Mapped[list[EnvelopeBudgetExpense]] = relationship(
        back_populates="parent",
        cascade="all, delete-orphan",
    )
    envelope: Mapped[Envelope | None] = relationship(
        back_populates="budget_expenses",
        foreign_keys=[envelope_id],
    )
    recurrence: Mapped[Recurrence | None] = relationship()
