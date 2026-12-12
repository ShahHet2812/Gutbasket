"""Reserve before provider I/O. Never hold a DB transaction across a network call."""

from dataclasses import dataclass
from datetime import date
from math import ceil, floor, isfinite

from sqlalchemy import Engine, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models import ChatSpend
from app.utils.clock import Clock, system_clock, to_business_time

_UNITS = 1_000_000


@dataclass(frozen=True)
class Reservation:
    day: date
    units: int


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
        day = self._day()
        # One conditional write covers both the first request and races across workers.
        insert = sqlite_insert if self.engine.dialect.name == "sqlite" else pg_insert
        stmt = (
            insert(ChatSpend)
            .values(day=day, micro_inr=units)
            .on_conflict_do_update(
                index_elements=[ChatSpend.day],
                set_={"micro_inr": ChatSpend.micro_inr + units},
                where=ChatSpend.micro_inr <= limit - units,
            )
        )
        with self.engine.begin() as conn:
            if conn.execute(stmt).rowcount != 1:
                return None
        return Reservation(day, units)

    def settle(self, reservation: Reservation, actual_inr: float) -> None:
        # Reconcile on the original day even if the response arrived after midnight.
        if not isfinite(actual_inr) or actual_inr < 0:
            return
        delta = ceil(actual_inr * _UNITS) - reservation.units
        with self.engine.begin() as conn:
            conn.execute(
                update(ChatSpend)
                .where(ChatSpend.day == reservation.day)
                .values(micro_inr=ChatSpend.micro_inr + delta)
            )

    @property
    def spent_today_inr(self) -> float:
        with self.engine.connect() as conn:
            units = conn.scalar(select(ChatSpend.micro_inr).where(ChatSpend.day == self._day()))
        return (units or 0) / _UNITS
