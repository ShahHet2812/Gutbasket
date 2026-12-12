"""Small-team PostgreSQL runtime. Row locks are held only during local state changes."""

import hashlib
import logging
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.metrics import RequestMetrics, RouteStats
from app.models import RuntimeEntry
from app.services.ai.assistant import AssistantAnswer, AssistantStats, Source
from app.utils.clock import system_clock

logger = logging.getLogger(__name__)


@contextmanager
def locked(engine: Engine, key: str) -> Iterator[RuntimeEntry]:
    with Session(engine) as session, session.begin():
        # Lock existing rows before maintenance can remove an expired entry. Concurrent
        # first writers may race to insert, but the new row has no expiry until locked.
        entry = session.get(RuntimeEntry, key, with_for_update=True)
        if entry is None:
            session.execute(
                insert(RuntimeEntry).values(key=key, payload={}).on_conflict_do_nothing()
            )
            entry = session.get_one(RuntimeEntry, key, with_for_update=True)
        yield entry


class SharedLimiter:
    def __init__(self, engine: Engine, limit: int) -> None:
        self.engine = engine
        self.limit = limit

    def allow(self, key: str) -> bool:
        digest = hashlib.sha256(key.encode()).hexdigest()
        with locked(self.engine, "rate:" + digest) as entry:
            now = system_clock()
            # Stored only as seconds on the India business clock, never a raw identity.
            second = now.toordinal() * 86400 + now.hour * 3600 + now.minute * 60 + now.second
            events = [t for t in entry.payload.get("times", []) if second - t < 60]
            if len(events) >= self.limit:
                return False
            entry.payload = {"times": [*events, second]}
            entry.expires = now + timedelta(seconds=60)
        return True


class SharedMetrics(RequestMetrics):
    def __init__(self, engine: Engine) -> None:
        super().__init__()
        self.engine = engine

    def observe(self, route: str, status: int, duration_ms: float) -> None:
        try:
            with locked(self.engine, "http:" + route) as entry:
                stats = RouteStats(**entry.payload)
                stats.observe(status, duration_ms)
                entry.payload = asdict(stats)
        except SQLAlchemyError:
            # Probes and ordinary responses must still work if telemetry cannot be saved.
            logger.warning("request_metrics_unavailable")

    def snapshot(self) -> dict:
        local = RequestMetrics()
        with Session(self.engine) as session:
            for entry in session.scalars(
                select(RuntimeEntry).where(RuntimeEntry.key.startswith("http:"))
            ):
                local._routes[entry.key[5:]] = RouteStats(**entry.payload)
        return local.snapshot()


class SharedAssistantStats(AssistantStats):
    def __init__(self, engine: Engine) -> None:
        super().__init__()
        self.engine = engine

    def record(self, answer: AssistantAnswer) -> None:
        try:
            with locked(self.engine, "chat:stats") as row:
                prev = row.payload.copy()
                stats = AssistantStats(routes=Counter(prev.pop("routes", {})), **prev)
                stats.record(answer)
                row.payload = stats.snapshot()
        except SQLAlchemyError:
            logger.warning("chat_metrics_unavailable")

    def snapshot(self) -> dict:
        with Session(self.engine) as session:
            row = session.get(RuntimeEntry, "chat:stats")
            return row.payload if row else super().snapshot()

    @property
    def degraded(self) -> bool:
        return bool(self.snapshot()["consecutive_failures"] >= self.DEGRADED_AFTER)


class SharedAnswerCache:
    """Bounded slots. A collision evicts an answer but never returns a different key."""

    def __init__(self, engine: Engine, size: int) -> None:
        self.engine = engine
        self.size = size

    def slot(self, key: str) -> str:
        return f"faq:{int(key, 16) % self.size}"

    def get(self, key: str) -> AssistantAnswer | None:
        result = None
        with Session(self.engine) as session:
            row = session.get(RuntimeEntry, self.slot(key))
            if row and row.expires and row.expires > system_clock() and row.payload["key"] == key:
                data = row.payload["value"].copy()
                data["sources"] = [Source(**s) for s in data["sources"]]
                result = AssistantAnswer(**data)
        with locked(self.engine, "chat:cache") as record:
            field = "hits" if result else "misses"
            record.payload = {**record.payload, field: record.payload.get(field, 0) + 1}
        return result

    def set(self, key: str, value: AssistantAnswer) -> None:
        with locked(self.engine, self.slot(key)) as row:
            row.expires = system_clock() + timedelta(minutes=15)
            row.payload = {"key": key, "value": {**value.to_dict(), "question": ""}}

    def snapshot(self) -> dict:
        with Session(self.engine) as session:
            row = session.get(RuntimeEntry, "chat:cache")
            count = session.scalar(
                select(func.count())
                .select_from(RuntimeEntry)
                .where(RuntimeEntry.key.startswith("faq:"), RuntimeEntry.expires > system_clock())
            )
            return {"hits": 0, "misses": 0, **(row.payload if row else {}), "size": count}


def purge_expired(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(delete(RuntimeEntry).where(RuntimeEntry.expires <= system_clock()))
