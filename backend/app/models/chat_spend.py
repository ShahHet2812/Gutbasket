from datetime import date

from sqlalchemy import BigInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChatSpend(Base):
    """One row per India business day, including outstanding reservations."""

    __tablename__ = "chat_spend"
    day: Mapped[date] = mapped_column(primary_key=True)
    micro_inr: Mapped[int] = mapped_column(BigInteger)
