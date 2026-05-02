"""phase 15 budgeting: category + envelope worksheet tables

Revision ID: k1l2m3n4o5p6
Revises: j2k3l4m5n6o7

Replaces use of ``plans`` for dashboard envelope ``planned`` amounts (new envelope
budget expense leaf rows). Legacy ``plans`` table remains for DB compatibility.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "k1l2m3n4o5p6"
down_revision: Union[str, Sequence[str], None] = "j2k3l4m5n6o7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "category_budget_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column(
            "entry_kind",
            sa.String(length=20),
            nullable=False,
        ),
        # 0 = planning-period template; for entry_kind ``year`` use calendar year e.g. 2026.
        sa.Column("year_value", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("amount", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("category_id", "entry_kind", "year_value", name="uq_category_budget_cat_kind_year"),
    )
    op.create_index("ix_category_budget_entries_category_id", "category_budget_entries", ["category_id"])

    op.create_table(
        "envelope_budget_incomes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_monthly", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("envelope_id", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recurrence_id", sa.Integer(), nullable=True),
        sa.Column("account_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["envelope_id"], ["envelopes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["recurrence_id"], ["recurrences.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_envelope_budget_incomes_envelope_id", "envelope_budget_incomes", ["envelope_id"])

    op.create_table(
        "envelope_budget_expenses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_monthly", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column(
            "planning_frequency",
            sa.String(length=20),
            nullable=False,
            server_default="monthly",
        ),
        sa.Column("envelope_id", sa.Integer(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recurrence_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["envelope_id"], ["envelopes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["parent_id"], ["envelope_budget_expenses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recurrence_id"], ["recurrences.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_envelope_budget_expenses_parent_id", "envelope_budget_expenses", ["parent_id"])
    op.create_index("ix_envelope_budget_expenses_envelope_id", "envelope_budget_expenses", ["envelope_id"])


def downgrade() -> None:
    op.drop_index("ix_envelope_budget_expenses_envelope_id", table_name="envelope_budget_expenses")
    op.drop_index("ix_envelope_budget_expenses_parent_id", table_name="envelope_budget_expenses")
    op.drop_table("envelope_budget_expenses")
    op.drop_index("ix_envelope_budget_incomes_envelope_id", table_name="envelope_budget_incomes")
    op.drop_table("envelope_budget_incomes")
    op.drop_index("ix_category_budget_entries_category_id", table_name="category_budget_entries")
    op.drop_table("category_budget_entries")
