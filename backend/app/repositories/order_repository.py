from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Order

_SHIPPED = "shipped"
MAX_AWB_MATCHES = 10


class OrderRepository:
    """All order queries. Every query is built with the ORM, so values are bound parameters."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_order_id(self, order_id: str) -> Order | None:
        return self.session.scalar(select(Order).where(Order.order_id == order_id))

    def list_by_awb(self, awb: str) -> Sequence[Order]:
        """AWBs are not unique across couriers/customers in the source data: return every match."""
        stmt = (
            select(Order)
            .where(Order.awb == awb)
            .order_by(Order.created_at.desc(), Order.order_id.desc())
            .limit(MAX_AWB_MATCHES)
        )
        return self.session.scalars(stmt).all()

    def count_for_phone(self, phone: str) -> int:
        stmt = select(func.count()).select_from(Order).where(Order.customer_phone == phone)
        return int(self.session.scalar(stmt) or 0)

    def list_for_phone(
        self, phone: str, limit: int, after: tuple[datetime, str] | None = None
    ) -> Sequence[Order]:
        stmt = select(Order).where(Order.customer_phone == phone)
        if after:
            created_at, order_id = after
            stmt = stmt.where(
                or_(
                    Order.created_at < created_at,
                    and_(Order.created_at == created_at, Order.order_id < order_id),
                )
            )
        stmt = stmt.order_by(Order.created_at.desc(), Order.order_id.desc()).limit(limit)
        return self.session.scalars(stmt).all()

    def latest_for_phones(self, phones: Sequence[str]) -> dict[str, Order]:
        """Each phone's newest order (ties broken by order_id), one row per phone.

        ROW_NUMBER() picks the winner inside SQLite, so only len(phones) Order objects are
        loaded however long each customer's history is.
        """
        if not phones:
            return {}
        rank = (
            func.row_number()
            .over(
                partition_by=Order.customer_phone,
                order_by=(Order.created_at.desc(), Order.order_id.desc()),
            )
            .label("rank")
        )
        ranked = select(Order.id, rank).where(Order.customer_phone.in_(list(phones))).subquery()
        stmt = select(Order).join(ranked, Order.id == ranked.c.id).where(ranked.c.rank == 1)
        return {order.customer_phone: order for order in self.session.scalars(stmt)}

    # ---- delayed / dispatch unknown -------------------------------------------------------

    @staticmethod
    def _delayed_clause(cutoff: datetime) -> ColumnElement[bool]:
        return and_(
            Order.status == _SHIPPED, Order.shipped_at.is_not(None), Order.shipped_at < cutoff
        )

    @staticmethod
    def _dispatch_unknown_clause() -> ColumnElement[bool]:
        return and_(Order.status == _SHIPPED, Order.shipped_at.is_(None))

    def list_delayed(
        self, cutoff: datetime, after: tuple[datetime, str] | None, limit: int
    ) -> Sequence[Order]:
        """Oldest dispatch first; keyset on (shipped_at, order_id)."""
        stmt = select(Order).where(self._delayed_clause(cutoff))
        if after is not None:
            shipped_at, order_id = after
            stmt = stmt.where(
                or_(
                    Order.shipped_at > shipped_at,
                    and_(Order.shipped_at == shipped_at, Order.order_id > order_id),
                )
            )
        stmt = stmt.order_by(Order.shipped_at.asc(), Order.order_id.asc()).limit(limit)
        return self.session.scalars(stmt).all()

    def count_delayed(self, cutoff: datetime) -> int:
        stmt = select(func.count()).select_from(Order).where(self._delayed_clause(cutoff))
        return int(self.session.scalar(stmt) or 0)

    def list_dispatch_unknown(
        self, after: tuple[datetime, str] | None, limit: int
    ) -> Sequence[Order]:
        """Oldest order first; keyset on (created_at, order_id)."""
        stmt = select(Order).where(self._dispatch_unknown_clause())
        if after is not None:
            created_at, order_id = after
            stmt = stmt.where(
                or_(
                    Order.created_at > created_at,
                    and_(Order.created_at == created_at, Order.order_id > order_id),
                )
            )
        stmt = stmt.order_by(Order.created_at.asc(), Order.order_id.asc()).limit(limit)
        return self.session.scalars(stmt).all()

    def count_dispatch_unknown(self) -> int:
        stmt = select(func.count()).select_from(Order).where(self._dispatch_unknown_clause())
        return int(self.session.scalar(stmt) or 0)

    @staticmethod
    def _missing_tracking_clause() -> ColumnElement[bool]:
        return and_(Order.status == _SHIPPED, or_(Order.awb.is_(None), Order.courier.is_(None)))

    def list_missing_tracking(
        self, after: tuple[datetime, str] | None, limit: int
    ) -> Sequence[Order]:
        """Oldest order first; keyset on (created_at, order_id)."""
        stmt = select(Order).where(self._missing_tracking_clause())
        if after is not None:
            created_at, order_id = after
            stmt = stmt.where(
                or_(
                    Order.created_at > created_at,
                    and_(Order.created_at == created_at, Order.order_id > order_id),
                )
            )
        stmt = stmt.order_by(Order.created_at.asc(), Order.order_id.asc()).limit(limit)
        return self.session.scalars(stmt).all()

    def count_missing_tracking(self) -> int:
        stmt = select(func.count()).select_from(Order).where(self._missing_tracking_clause())
        return int(self.session.scalar(stmt) or 0)

    def count_needing_attention(self, cutoff: datetime) -> int:
        """Distinct shipped orders that are delayed, missing tracking or missing a dispatch date."""
        stmt = (
            select(func.count())
            .select_from(Order)
            .where(
                or_(
                    self._delayed_clause(cutoff),
                    self._missing_tracking_clause(),
                    self._dispatch_unknown_clause(),
                )
            )
        )
        return int(self.session.scalar(stmt) or 0)

    # ---- analytics ------------------------------------------------------------------------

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
