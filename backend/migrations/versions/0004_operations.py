"""Reconciliable chat holds and cross-worker runtime state."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.create_table(
        "chat_holds",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("day", sa.Date(), nullable=False, index=True),
        sa.Column("reserved_at", sa.DateTime(), nullable=False),
        sa.Column("reserved_units", sa.BigInteger(), nullable=False),
        sa.Column("actual_units", sa.BigInteger()),
        sa.Column("settled_at", sa.DateTime()),
        sa.Column("operator", sa.String(320)),
    )
    op.create_table(
        "runtime_entries",
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("expires", sa.DateTime(), index=True),
    )


def downgrade() -> None:
    op.drop_table("runtime_entries")
    op.drop_table("chat_holds")
