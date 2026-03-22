"""default envelope system_role

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-03-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("envelopes") as batch_op:
        batch_op.add_column(sa.Column("system_role", sa.String(length=40), nullable=True))
    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_envelopes_system_role "
            "ON envelopes (system_role) WHERE system_role IS NOT NULL"
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP INDEX IF EXISTS ix_envelopes_system_role"))
    with op.batch_alter_table("envelopes") as batch_op:
        batch_op.drop_column("system_role")
