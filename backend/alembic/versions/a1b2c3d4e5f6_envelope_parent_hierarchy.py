"""envelope parent hierarchy

Revision ID: a1b2c3d4e5f6
Revises: dfe6b728c430
Create Date: 2026-03-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "dfe6b728c430"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    uqs = insp.get_unique_constraints("envelopes")
    uq_name = next(
        (u["name"] for u in uqs if set(u.get("column_names") or []) == {"name"}),
        None,
    )

    with op.batch_alter_table("envelopes") as batch_op:
        batch_op.add_column(sa.Column("parent_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_envelopes_parent_id",
            "envelopes",
            ["parent_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        if uq_name:
            batch_op.drop_constraint(uq_name, type_="unique")

    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_envelopes_name_root "
            "ON envelopes (name) WHERE parent_id IS NULL"
        )
    )
    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_envelopes_parent_child_name "
            "ON envelopes (parent_id, name) WHERE parent_id IS NOT NULL"
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP INDEX IF EXISTS ix_envelopes_parent_child_name"))
    op.execute(sa.text("DROP INDEX IF EXISTS ix_envelopes_name_root"))

    with op.batch_alter_table("envelopes") as batch_op:
        batch_op.drop_constraint("fk_envelopes_parent_id", type_="foreignkey")
        batch_op.drop_column("parent_id")
        batch_op.create_unique_constraint("uq_envelopes_name", ["name"])
