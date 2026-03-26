"""category name unique per type

Revision ID: 2eb6678bcc4b
Revises: c3d4e5f6a7b8
Create Date: 2026-03-26 18:31:21.217975

SQLite: table rebuild (batch mode cannot drop the legacy unnamed UNIQUE(name)).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "2eb6678bcc4b"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise NotImplementedError(
            "Revision 2eb6678bcc4b targets SQLite only; extend if another backend is added."
        )

    op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        op.create_table(
            "categories_new",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("type", sa.String(length=7), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("name", "type", name="uq_categories_name_type"),
        )
        op.execute(
            sa.text(
                "INSERT INTO categories_new (id, name, type, created_at, updated_at) "
                "SELECT id, name, type, created_at, updated_at FROM categories"
            )
        )
        op.drop_table("categories")
        op.execute(sa.text("ALTER TABLE categories_new RENAME TO categories"))
    finally:
        op.execute(sa.text("PRAGMA foreign_keys=ON"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise NotImplementedError(
            "Revision 2eb6678bcc4b targets SQLite only; extend if another backend is added."
        )

    dup = bind.execute(
        sa.text(
            "SELECT name FROM categories GROUP BY name HAVING COUNT(DISTINCT type) > 1"
        )
    ).fetchall()
    if dup:
        names = ", ".join(repr(r[0]) for r in dup)
        raise RuntimeError(
            f"Cannot downgrade: the same category name is used for both income and "
            f"expense ({names}). Rename or merge those categories first."
        )

    op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        op.create_table(
            "categories_new",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("type", sa.String(length=7), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("name", name="uq_categories_name_only"),
        )
        op.execute(
            sa.text(
                "INSERT INTO categories_new (id, name, type, created_at, updated_at) "
                "SELECT id, name, type, created_at, updated_at FROM categories"
            )
        )
        op.drop_table("categories")
        op.execute(sa.text("ALTER TABLE categories_new RENAME TO categories"))
    finally:
        op.execute(sa.text("PRAGMA foreign_keys=ON"))
