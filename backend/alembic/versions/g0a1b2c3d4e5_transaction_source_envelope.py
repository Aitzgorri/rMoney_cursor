"""transaction source_envelope_id for envelope-to-envelope moves

Revision ID: g0a1b2c3d4e5
Revises: f8a9b0c1d2e3

Adds ``source_envelope_id`` on ``transactions`` for ``envelope_transfer`` rows
(destination remains ``envelope_id``). New ``TransactionType`` value is stored
as the existing enum column allows (SQLite).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "g0a1b2c3d4e5"
down_revision: Union[str, Sequence[str], None] = "f8a9b0c1d2e3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.add_column(sa.Column("source_envelope_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_transactions_source_envelope_id_envelopes",
            "envelopes",
            ["source_envelope_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_constraint(
            "fk_transactions_source_envelope_id_envelopes", type_="foreignkey"
        )
        batch_op.drop_column("source_envelope_id")
