from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    customer_phone: Mapped[str] = mapped_column(String(15))
    customer_name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), index=True)
    courier: Mapped[str | None] = mapped_column(String(50), nullable=True)
    awb: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    pincode: Mapped[str] = mapped_column(String(10))
    items: Mapped[str] = mapped_column(String(300))
    total: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        # Serves "all orders for this phone, newest first" straight from the index.
        Index("ix_orders_phone_created", "customer_phone", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
    )
