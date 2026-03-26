"""settings planning_period_start_day

Revision ID: h0b1c2d3e4f5
Revises: g0a1b2c3d4e5

Adds ``planning_period_start_day`` (1–31, default 1) to ``settings`` for custom
budget/reporting windows (e.g. 15th → 14th next month).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "h0b1c2d3e4f5"
down_revision: Union[str, Sequence[str], None] = "g0a1b2c3d4e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.add_column(
            sa.Column(
                "planning_period_start_day",
                sa.Integer(),
                nullable=False,
                server_default="1",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("planning_period_start_day")
