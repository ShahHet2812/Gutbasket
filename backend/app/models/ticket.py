from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    customer_phone: Mapped[str] = mapped_column(String(15))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    channel: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        Index("ix_tickets_phone_status", "customer_phone", "status"),
        # Ticket queue: status filter, newest first, ties by ticket_id (keyset pagination).
        Index("ix_tickets_status_created_id", "status", "created_at", "ticket_id"),
    )
