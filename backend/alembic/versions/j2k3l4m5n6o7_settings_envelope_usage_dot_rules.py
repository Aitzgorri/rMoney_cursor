"""settings envelope_usage_dot_rules_json

Revision ID: j2k3l4m5n6o7
Revises: i0j1k2l3m4n5

Stores JSON for dashboard envelope usage-vs-plan colored dots (threshold bands).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from schemas.envelope_usage_dot import DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON

revision: str = "j2k3l4m5n6o7"
down_revision: Union[str, Sequence[str], None] = "i0j1k2l3m4n5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite: single-quoted default; JSON uses only double quotes.
    escaped = DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON.replace("'", "''")
    with op.batch_alter_table("settings") as batch_op:
        batch_op.add_column(
            sa.Column(
                "envelope_usage_dot_rules_json",
                sa.Text(),
                nullable=False,
                server_default=sa.text(f"('{escaped}')"),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("envelope_usage_dot_rules_json")
