"""Add planning_frequency to envelope_budget_incomes."""

from alembic import op
import sqlalchemy as sa

revision = "l1m2n3o4p5q6"
down_revision = "k1l2m3n4o5p6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c["name"] for c in insp.get_columns("envelope_budget_incomes")]
    if "planning_frequency" in cols:
        return
    op.add_column(
        "envelope_budget_incomes",
        sa.Column(
            "planning_frequency",
            sa.String(20),
            nullable=False,
            server_default="monthly",
        ),
    )
    op.alter_column("envelope_budget_incomes", "planning_frequency", server_default=None)


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = [c["name"] for c in insp.get_columns("envelope_budget_incomes")]
    if "planning_frequency" not in cols:
        return
    op.drop_column("envelope_budget_incomes", "planning_frequency")
