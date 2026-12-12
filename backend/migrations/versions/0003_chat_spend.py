"""Daily chat spend and in-flight reservations in millionths of a rupee."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.create_table(
        "chat_spend",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("micro_inr", sa.BigInteger(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("chat_spend")
