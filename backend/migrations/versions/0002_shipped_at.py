"""Dispatch time for the delayed-shipment rule, plus indexes for the tie-broken history.

Adds nullable orders.shipped_at (existing rows stay NULL = "dispatch date unavailable"),
a CHECK that dispatch is never before creation, an index for the delayed list, and widens
the phone and ticket-queue indexes with order_id / ticket_id so tie-broken, keyset-paginated
orderings are read straight from the index.

Downgrade drops shipped_at and its data: take a backup first (scripts/db.py backup).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("orders") as batch:
        batch.add_column(sa.Column("shipped_at", sa.DateTime(), nullable=True))
        batch.create_check_constraint(
            "ck_orders_shipped_after_created", "shipped_at IS NULL OR shipped_at >= created_at"
        )
    op.drop_index("ix_orders_phone_created", table_name="orders")
    op.create_index(
        "ix_orders_phone_created_order", "orders", ["customer_phone", "created_at", "order_id"]
    )
    op.create_index("ix_orders_status_shipped", "orders", ["status", "shipped_at", "order_id"])
    op.drop_index("ix_tickets_status_created", table_name="tickets")
    op.create_index(
        "ix_tickets_status_created_id", "tickets", ["status", "created_at", "ticket_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_tickets_status_created_id", table_name="tickets")
    op.create_index("ix_tickets_status_created", "tickets", ["status", "created_at"])
    op.drop_index("ix_orders_status_shipped", table_name="orders")
    op.drop_index("ix_orders_phone_created_order", table_name="orders")
    op.create_index("ix_orders_phone_created", "orders", ["customer_phone", "created_at"])
    with op.batch_alter_table("orders") as batch:
        batch.drop_constraint("ck_orders_shipped_after_created", type_="check")
        batch.drop_column("shipped_at")
