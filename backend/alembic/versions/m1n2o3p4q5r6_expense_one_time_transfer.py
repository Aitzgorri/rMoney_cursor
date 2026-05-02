"""Add one_time_transfer_amount to envelope_budget_expenses (leaf lines)."""

from alembic import op
import sqlalchemy as sa

revision = "m1n2o3p4q5r6"
down_revision = "l1m2n3o4p5q6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c["name"] for c in insp.get_columns("envelope_budget_expenses")]
    if "one_time_transfer_amount" in cols:
        return
    op.add_column(
        "envelope_budget_expenses",
        sa.Column("one_time_transfer_amount", sa.Numeric(18, 6), nullable=True),
    )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c["name"] for c in insp.get_columns("envelope_budget_expenses")]
    if "one_time_transfer_amount" not in cols:
        return
    op.drop_column("envelope_budget_expenses", "one_time_transfer_amount")
