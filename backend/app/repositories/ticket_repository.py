from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Ticket

OPEN = "open"


class TicketRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, ticket_id: str) -> Ticket | None:
        return self.session.scalar(select(Ticket).where(Ticket.ticket_id == ticket_id))

    def _filtered(self, status: str | None, phone: str | None):  # type: ignore[no-untyped-def]
        stmt = select(Ticket)
        if status:
            stmt = stmt.where(Ticket.status == status)
        if phone:
            stmt = stmt.where(Ticket.customer_phone == phone)
        return stmt

    def list_filtered(
        self,
        status: str | None,
        phone: str | None,
        before: tuple[datetime, str] | None,
        limit: int,
    ) -> Sequence[Ticket]:
        """Newest first; keyset on (created_at, ticket_id) descending."""
        stmt = self._filtered(status, phone)
        if before is not None:
            created_at, ticket_id = before
            stmt = stmt.where(
                or_(
                    Ticket.created_at < created_at,
                    and_(Ticket.created_at == created_at, Ticket.ticket_id < ticket_id),
                )
            )
        stmt = stmt.order_by(Ticket.created_at.desc(), Ticket.ticket_id.desc()).limit(limit)
        return self.session.scalars(stmt).all()

    def count(self, status: str | None, phone: str | None) -> int:
        stmt = select(func.count()).select_from(self._filtered(status, phone).subquery())
        return int(self.session.scalar(stmt) or 0)

    def open_counts_for_phones(self, phones: Sequence[str]) -> dict[str, int]:
        if not phones:
            return {}
        stmt = (
            select(Ticket.customer_phone, func.count())
            .where(Ticket.status == OPEN, Ticket.customer_phone.in_(phones))
            .group_by(Ticket.customer_phone)
        )
        return {phone: int(n) for phone, n in self.session.execute(stmt)}

    def _multi_open_subquery(self):  # type: ignore[no-untyped-def]
        return (
            select(
                Ticket.customer_phone.label("phone"),
                func.count().label("open_count"),
                func.aggregate_strings(Ticket.ticket_id, ",").label("ticket_ids"),
                func.max(Ticket.created_at).label("last_ticket_at"),
            )
            .where(Ticket.status == OPEN)
            .group_by(Ticket.customer_phone)
            .having(func.count() > 1)
            .subquery()
        )

    def customers_with_multiple_open(
        self, offset: int, limit: int
    ) -> list[tuple[str, int, list[str], object]]:
        sub = self._multi_open_subquery()
        stmt = (
            select(sub.c.phone, sub.c.open_count, sub.c.ticket_ids, sub.c.last_ticket_at)
            .order_by(sub.c.open_count.desc(), sub.c.last_ticket_at.desc(), sub.c.phone)
            .offset(offset)
            .limit(limit)
        )
        return [
            (phone, int(n), sorted(str(ids).split(",")), last)
            for phone, n, ids, last in self.session.execute(stmt)
        ]

    def count_customers_with_multiple_open(self) -> int:
        stmt = select(func.count()).select_from(self._multi_open_subquery())
        return int(self.session.scalar(stmt) or 0)

    def count_open(self) -> int:
        return self.count(OPEN, None)

    def count_by_channel(self) -> list[tuple[str, int]]:
        stmt = (
            select(Ticket.channel, func.count())
            .group_by(Ticket.channel)
            .order_by(func.count().desc())
        )
        return [(channel, int(n)) for channel, n in self.session.execute(stmt)]
