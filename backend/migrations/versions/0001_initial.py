"""Initial schema: orders and tickets, as created by the original create_all() startup.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.String(20), nullable=False),
        sa.Column("customer_phone", sa.String(15), nullable=False),
        sa.Column("customer_name", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("courier", sa.String(50), nullable=True),
        sa.Column("awb", sa.String(30), nullable=True),
        sa.Column("pincode", sa.String(10), nullable=False),
        sa.Column("items", sa.String(300), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
    )
    op.create_index("ix_orders_order_id", "orders", ["order_id"], unique=True)
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_orders_awb", "orders", ["awb"])
    op.create_index("ix_orders_phone_created", "orders", ["customer_phone", "created_at"])
    op.create_index("ix_orders_status_created", "orders", ["status", "created_at"])

    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ticket_id", sa.String(20), nullable=False),
        sa.Column("customer_phone", sa.String(15), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("message", sa.String(1000), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
    )
    op.create_index("ix_tickets_ticket_id", "tickets", ["ticket_id"], unique=True)
    op.create_index("ix_tickets_phone_status", "tickets", ["customer_phone", "status"])
    op.create_index("ix_tickets_status_created", "tickets", ["status", "created_at"])


def downgrade() -> None:
    op.drop_table("tickets")
    op.drop_table("orders")
