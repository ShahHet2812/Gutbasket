"""Reserve before provider I/O. Never hold a DB transaction across a network call."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, floor, isfinite
from uuid import uuid4

from sqlalchemy import Engine, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models import ChatHold, ChatSpend
from app.utils.clock import Clock, system_clock, to_business_time

_UNITS = 1_000_000


@dataclass(frozen=True)
class Reservation:
    day: date
    units: int
    id: str


class SpendGuard:
    def __init__(
        self, daily_budget_inr: float, engine: Engine, clock: Clock = system_clock
    ) -> None:
        self.daily_budget_inr = daily_budget_inr
        self.engine = engine
        self.clock = clock

    def _day(self) -> date:
        return to_business_time(self.clock()).date()

    def reserve(self, upper_inr: float | None) -> Reservation | None:
        if upper_inr is None or not isfinite(upper_inr) or upper_inr <= 0:
            return None
        units = ceil(upper_inr * _UNITS)
        limit = floor(self.daily_budget_inr * _UNITS)
        if units > limit:
            return None
        now = to_business_time(self.clock())
        day = now.date()
        hold = Reservation(day, units, uuid4().hex)
        # One conditional write covers both the first request and races across workers.
        upsert = sqlite_insert if self.engine.dialect.name == "sqlite" else pg_insert
        stmt = (
            upsert(ChatSpend)
            .values(day=day, micro_inr=units)
            .on_conflict_do_update(
                index_elements=[ChatSpend.day],
                set_={"micro_inr": ChatSpend.micro_inr + units},
                where=ChatSpend.micro_inr <= limit - units,
            )
        )
        with self.engine.begin() as conn:
            if conn.scalar(stmt.returning(ChatSpend.day)) is None:
                return None
            conn.execute(
                insert(ChatHold).values(id=hold.id, day=day, reserved_at=now, reserved_units=units)
            )
        return hold

    def pending(self) -> list[ChatHold]:
        """Show current-day holds after a grace period longer than the HTTP timeout."""
        now = to_business_time(self.clock())
        with Session(self.engine) as session:
            return list(
                session.scalars(
                    select(ChatHold)
                    .where(
                        ChatHold.day == now.date(),
                        ChatHold.actual_units.is_(None),
                        ChatHold.reserved_at <= now - timedelta(minutes=30),
                    )
                    .order_by(ChatHold.reserved_at)
                    .limit(100)
                )
            )

    def reconcile(self, hold_id: str, actual_inr: float, operator: str) -> bool:
        return self._settle(hold_id, actual_inr, operator)

    def settle(self, reservation: Reservation, actual_inr: float) -> None:
        self._settle(reservation.id, actual_inr, None)

    def _settle(self, hold_id: str, actual_inr: float, operator: str | None) -> bool:
        if not isfinite(actual_inr) or actual_inr < 0:
            return False
        now = to_business_time(self.clock())
        units = ceil(actual_inr * _UNITS)
        stmt = update(ChatHold).where(ChatHold.id == hold_id, ChatHold.actual_units.is_(None))
        if operator is not None:
            stmt = stmt.where(
                ChatHold.day == now.date(), ChatHold.reserved_at <= now - timedelta(minutes=30)
            )
        # One winner even if two admins reconcile the same hold concurrently.
        with self.engine.begin() as conn:
            row = conn.execute(
                stmt.values(actual_units=units, settled_at=now, operator=operator).returning(
                    ChatHold.day, ChatHold.reserved_units
                )
            ).first()
            if row is None:
                return False
            conn.execute(
                update(ChatSpend)
                .where(ChatSpend.day == row.day)
                .values(micro_inr=ChatSpend.micro_inr + units - row.reserved_units)
            )
            return True

    @property
    def spent_today_inr(self) -> float:
        with self.engine.connect() as conn:
            units = conn.scalar(select(ChatSpend.micro_inr).where(ChatSpend.day == self._day()))
        return (units or 0) / _UNITS
