from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Order

_SHIPPED = "shipped"


class OrderRepository:
    """All order queries. Every query is built with the ORM, so values are bound parameters."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_order_id(self, order_id: str) -> Order | None:
        return self.session.scalar(select(Order).where(Order.order_id == order_id))

    def get_by_awb(self, awb: str) -> Order | None:
        return self.session.scalar(select(Order).where(Order.awb == awb))

    def list_for_phone(self, phone: str) -> Sequence[Order]:
        stmt = (
            select(Order)
            .where(Order.customer_phone == phone)
            .order_by(Order.created_at.desc(), Order.order_id.desc())
        )
        return self.session.scalars(stmt).all()

    def latest_for_phones(self, phones: Sequence[str]) -> dict[str, Order]:
        if not phones:
            return {}
        stmt = (
            select(Order)
            .where(Order.customer_phone.in_(phones))
            .order_by(Order.customer_phone, Order.created_at.desc(), Order.order_id.desc())
        )
        latest: dict[str, Order] = {}
        for order in self.session.scalars(stmt):
            latest.setdefault(order.customer_phone, order)
        return latest

    def _delayed_clause(self, cutoff: datetime):  # type: ignore[no-untyped-def]
        return and_(Order.status == _SHIPPED, Order.created_at < cutoff)

    def list_delayed(self, cutoff: datetime, offset: int, limit: int) -> Sequence[Order]:
        stmt = (
            select(Order)
            .where(self._delayed_clause(cutoff))
            .order_by(Order.created_at.asc())
            .offset(offset)
            .limit(limit)
        )
        return self.session.scalars(stmt).all()

    def count_delayed(self, cutoff: datetime) -> int:
        stmt = select(func.count()).select_from(Order).where(self._delayed_clause(cutoff))
        return int(self.session.scalar(stmt) or 0)

    def count_needing_attention(self, cutoff: datetime) -> int:
        missing_tracking = and_(
            Order.status == _SHIPPED, or_(Order.awb.is_(None), Order.courier.is_(None))
        )
        stmt = (
            select(func.count())
            .select_from(Order)
            .where(or_(self._delayed_clause(cutoff), missing_tracking))
        )
        return int(self.session.scalar(stmt) or 0)

    def count_missing_tracking(self) -> int:
        stmt = (
            select(func.count())
            .select_from(Order)
            .where(Order.status == _SHIPPED, or_(Order.awb.is_(None), Order.courier.is_(None)))
        )
        return int(self.session.scalar(stmt) or 0)

    def count_total(self) -> int:
        return int(self.session.scalar(select(func.count()).select_from(Order)) or 0)

    def count_by_status(self) -> dict[str, int]:
        stmt = select(Order.status, func.count()).group_by(Order.status)
        return {status: int(n) for status, n in self.session.execute(stmt)}

    def count_by_courier(self) -> list[tuple[str | None, int]]:
        stmt = (
            select(Order.courier, func.count())
            .where(Order.status != "packed")
            .group_by(Order.courier)
            .order_by(func.count().desc())
        )
        return [(courier, int(n)) for courier, n in self.session.execute(stmt)]

    def daily_counts_since(self, since: datetime) -> list[tuple[str, int]]:
        day = func.date(Order.created_at)
        stmt = (
            select(day, func.count()).where(Order.created_at >= since).group_by(day).order_by(day)
        )
        return [(str(d), int(n)) for d, n in self.session.execute(stmt)]

    def revenue_total(self) -> int:
        stmt = select(func.coalesce(func.sum(Order.total), 0)).where(Order.status != "returned")
        return int(self.session.scalar(stmt) or 0)
