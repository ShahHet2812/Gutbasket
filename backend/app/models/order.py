from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    customer_phone: Mapped[str] = mapped_column(String(15))
    customer_name: Mapped[str] = mapped_column(String(100))
    # Naive timestamps are India business time (IST, UTC+05:30); see app/utils/clock.py.
    created_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), index=True)
    courier: Mapped[str | None] = mapped_column(String(50), nullable=True)
    awb: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    pincode: Mapped[str] = mapped_column(String(10))
    items: Mapped[str] = mapped_column(String(300))
    total: Mapped[int] = mapped_column(Integer)
    # When the courier took the parcel. Unknown (NULL) for orders without a dispatch event.
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        # "All orders for this phone, newest first, ties by order_id" read straight from the
        # index (SQLite walks it backwards for DESC, DESC).
        Index("ix_orders_phone_created_order", "customer_phone", "created_at", "order_id"),
        Index("ix_orders_status_created", "status", "created_at"),
        # Delayed-shipment list: status = 'shipped' AND shipped_at < cutoff, oldest first.
        Index("ix_orders_status_shipped", "status", "shipped_at", "order_id"),
        CheckConstraint(
            "shipped_at IS NULL OR shipped_at >= created_at", name="ck_orders_shipped_after_created"
        ),
    )
