"""
Investment ORM models: assets, asset_prices, dividend_events,
portfolios, portfolio_memberships, investment_transactions.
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
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base
from models._base import TimestampMixin


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class AssetType(str, PyEnum):
    stock = "stock"
    crypto = "crypto"
    cash = "cash"
    other = "other"


class InvestmentTransactionType(str, PyEnum):
    buy = "buy"
    sell = "sell"
    transfer = "transfer"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Asset(TimestampMixin, Base):
    """A tradeable instrument: stock, crypto, fiat currency, or other."""

    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_type: Mapped[AssetType] = mapped_column(Enum(AssetType), nullable=False)
    exchange: Mapped[str | None] = mapped_column(String(50))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    prices: Mapped[list[AssetPrice]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )
    dividend_events: Mapped[list[DividendEvent]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )
    portfolio_memberships: Mapped[list[PortfolioMembership]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )
    investment_transactions: Mapped[list[InvestmentTransaction]] = relationship(
        back_populates="asset"
    )


class AssetPrice(TimestampMixin, Base):
    """Latest price snapshot for an asset, updated by the scheduler."""

    __tablename__ = "asset_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    price: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    asset: Mapped[Asset] = relationship(back_populates="prices")


class DividendEvent(TimestampMixin, Base):
    __tablename__ = "dividend_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    pay_date: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    asset: Mapped[Asset] = relationship(back_populates="dividend_events")


class Portfolio(TimestampMixin, Base):
    """Hierarchical portfolio — supports sub-portfolios via self-referencing FK."""

    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("portfolios.id", ondelete="SET NULL")
    )

    parent: Mapped[Portfolio | None] = relationship(
        back_populates="children", remote_side="Portfolio.id"
    )
    children: Mapped[list[Portfolio]] = relationship(back_populates="parent")
    memberships: Mapped[list[PortfolioMembership]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )
    investment_transactions: Mapped[list[InvestmentTransaction]] = relationship(
        back_populates="portfolio"
    )


class PortfolioMembership(TimestampMixin, Base):
    """Many-to-many join between assets and portfolios."""

    __tablename__ = "portfolio_memberships"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )

    asset: Mapped[Asset] = relationship(back_populates="portfolio_memberships")
    portfolio: Mapped[Portfolio] = relationship(back_populates="memberships")


class InvestmentTransaction(TimestampMixin, Base):
    """Buy/sell/transfer record with portfolio assignment, fees, and cost basis data."""

    __tablename__ = "investment_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    portfolio_id: Mapped[int | None] = mapped_column(
        ForeignKey("portfolios.id", ondelete="SET NULL")
    )
    transaction_type: Mapped[InvestmentTransactionType] = mapped_column(
        Enum(InvestmentTransactionType), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    fees: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=0)
    fees_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000))

    asset: Mapped[Asset] = relationship(back_populates="investment_transactions")
    portfolio: Mapped[Portfolio | None] = relationship(
        back_populates="investment_transactions"
    )
