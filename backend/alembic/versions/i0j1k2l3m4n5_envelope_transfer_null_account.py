"""envelope_transfer transactions may omit account_id

Revision ID: i0j1k2l3m4n5
Revises: h0b1c2d3e4f5

Envelope-to-envelope moves are not tied to a bank account; ``account_id`` is NULL
for those rows. Other transaction types still require an account.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "i0j1k2l3m4n5"
down_revision: Union[str, Sequence[str], None] = "h0b1c2d3e4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.alter_column(
            "account_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.alter_column(
            "account_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
