"""
models package — import all ORM models so they are registered with Base
before Alembic autogenerate or SQLAlchemy metadata operations run.
"""

from models.finance import (
    Account,
    Category,
    CategoryBudgetEntry,
    CategoryType,
    Envelope,
    EnvelopeBudgetExpense,
    EnvelopeBudgetIncome,
    Plan,
    PeriodType,
    PlanType,
    Payee,
    Recurrence,
    RecurrenceFrequency,
    Setting,
    Transaction,
    TransactionType,
)
from models.import_profile import ImportProfile
from models.investments import (
    Asset,
    AssetPrice,
    AssetType,
    DividendEvent,
    InvestmentTransaction,
    InvestmentTransactionType,
    Portfolio,
    PortfolioMembership,
)

__all__ = [
    # finance
    "Setting",
    "Account",
    "Payee",
    "Category",
    "CategoryType",
    "Envelope",
    "CategoryBudgetEntry",
    "EnvelopeBudgetIncome",
    "EnvelopeBudgetExpense",
    "Recurrence",
    "RecurrenceFrequency",
    "Transaction",
    "TransactionType",
    "Plan",
    "PlanType",
    "PeriodType",
    # investments
    "Asset",
    "AssetType",
    "AssetPrice",
    "DividendEvent",
    "Portfolio",
    "PortfolioMembership",
    "InvestmentTransaction",
    "InvestmentTransactionType",
    # import
    "ImportProfile",
]
