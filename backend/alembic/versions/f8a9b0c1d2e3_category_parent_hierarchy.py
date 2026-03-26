"""category parent hierarchy (subcategories)

Revision ID: f8a9b0c1d2e3
Revises: 2eb6678bcc4b

SQLite: rebuild ``categories`` — drop global ``uq_categories_name_type``, add ``parent_id``
and partial unique indexes (root vs child), matching ``Envelope`` pattern.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f8a9b0c1d2e3"
down_revision: Union[str, Sequence[str], None] = "2eb6678bcc4b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise NotImplementedError(
            "Revision f8a9b0c1d2e3 targets SQLite only; extend if another backend is added."
        )

    op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        op.create_table(
            "categories_new",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("type", sa.String(length=7), nullable=False),
            sa.Column("parent_id", sa.Integer(), nullable=True),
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
            sa.ForeignKeyConstraint(
                ["parent_id"],
                ["categories_new.id"],
                ondelete="RESTRICT",
            ),
        )
        op.execute(
            sa.text(
                "INSERT INTO categories_new (id, name, type, parent_id, created_at, updated_at) "
                "SELECT id, name, type, NULL, created_at, updated_at FROM categories"
            )
        )
        op.drop_table("categories")
        op.execute(sa.text("ALTER TABLE categories_new RENAME TO categories"))
        op.execute(
            sa.text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_name_type_root "
                "ON categories (name, type) WHERE parent_id IS NULL"
            )
        )
        op.execute(
            sa.text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_parent_name "
                "ON categories (parent_id, name) WHERE parent_id IS NOT NULL"
            )
        )
    finally:
        op.execute(sa.text("PRAGMA foreign_keys=ON"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        raise NotImplementedError(
            "Revision f8a9b0c1d2e3 targets SQLite only; extend if another backend is added."
        )

    has_children = bind.execute(
        sa.text("SELECT 1 FROM categories WHERE parent_id IS NOT NULL LIMIT 1")
    ).fetchone()
    if has_children:
        raise RuntimeError(
            "Cannot downgrade: subcategories exist. Move them to top level or delete them first."
        )

    op.execute(sa.text("DROP INDEX IF EXISTS ix_categories_parent_name"))
    op.execute(sa.text("DROP INDEX IF EXISTS ix_categories_name_type_root"))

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
