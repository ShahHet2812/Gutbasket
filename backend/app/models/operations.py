from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChatHold(Base):
    """No customer content. A row links each outstanding or reconciled hold to its day."""

    __tablename__ = "chat_holds"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    day: Mapped[date] = mapped_column(index=True)
    reserved_at: Mapped[datetime]
    reserved_units: Mapped[int] = mapped_column(BigInteger)
    actual_units: Mapped[int | None] = mapped_column(BigInteger)
    settled_at: Mapped[datetime | None]
    operator: Mapped[str | None] = mapped_column(String(320))


class RuntimeEntry(Base):
    """PostgreSQL worker coordination. Never store raw request paths or prompts."""

    __tablename__ = "runtime_entries"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)
    expires: Mapped[datetime | None] = mapped_column(index=True)
