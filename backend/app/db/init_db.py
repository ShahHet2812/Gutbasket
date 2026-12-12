import csv
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from sqlalchemy import Engine, Table, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models import Order, Ticket
from app.utils.clock import to_business_time
from app.utils.phone import normalize_phone

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImportResult:
    rows_read: int
    rows_inserted: int

    @property
    def duplicates_skipped(self) -> int:
        return self.rows_read - self.rows_inserted


def create_schema(engine: Engine) -> None:
    """Tests only: build the schema straight from the models. Real databases use
    app.db.migrations.upgrade (a test checks the two produce the same schema)."""
    Base.metadata.create_all(engine)


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _parse_order_row(row: dict[str, str]) -> dict[str, Any]:
    phone = normalize_phone(row["customer_phone"])
    if phone is None:
        raise ValueError(f"invalid phone for order {row.get('order_id')!r}")
    return {
        "order_id": row["order_id"].strip().upper(),
        "customer_phone": phone,
        "customer_name": row["customer_name"].strip(),
        "created_at": to_business_time(datetime.fromisoformat(row["created_at"].strip())),
        "status": row["status"].strip().lower(),
        "courier": _blank_to_none(row.get("courier")),
        "awb": (_blank_to_none(row.get("awb")) or "").upper() or None,
        "pincode": row["pincode"].strip(),
        "items": row["items"].strip(),
        "total": int(float(row["total"])),
    }


def _parse_ticket_row(row: dict[str, str]) -> dict[str, Any]:
    phone = normalize_phone(row["customer_phone"])
    if phone is None:
        raise ValueError(f"invalid phone for ticket {row.get('ticket_id')!r}")
    return {
        "ticket_id": row["ticket_id"].strip().upper(),
        "customer_phone": phone,
        "created_at": to_business_time(datetime.fromisoformat(row["created_at"].strip())),
        "channel": row["channel"].strip().lower(),
        "message": row["message"].strip(),
        "status": row["status"].strip().lower(),
    }


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _bulk_insert_ignore(
    session: Session, model: type[Order] | type[Ticket], key: str, rows: list[dict[str, Any]]
) -> int:
    """INSERT ... ON CONFLICT DO NOTHING, so re-running an import never duplicates rows."""
    if not rows:
        return 0
    table = cast(Table, model.__table__)
    before = session.scalar(select(func.count()).select_from(table)) or 0
    insert = pg_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    # Chunked to stay well under SQLite's bound-parameter limit.
    for start in range(0, len(rows), 500):
        chunk = rows[start : start + 500]
        stmt = insert(table).values(chunk).on_conflict_do_nothing(index_elements=[key])
        session.execute(stmt)
    after = session.scalar(select(func.count()).select_from(table)) or 0
    return int(after - before)


def import_orders(session_factory: sessionmaker[Session], path: Path) -> ImportResult:
    rows = [_parse_order_row(r) for r in _read_csv(path)]
    with session_factory.begin() as session:
        inserted = _bulk_insert_ignore(session, Order, "order_id", rows)
    logger.info("orders_imported", extra={"rows_read": len(rows), "rows_inserted": inserted})
    return ImportResult(len(rows), inserted)


def import_tickets(session_factory: sessionmaker[Session], path: Path) -> ImportResult:
    rows = [_parse_ticket_row(r) for r in _read_csv(path)]
    with session_factory.begin() as session:
        inserted = _bulk_insert_ignore(session, Ticket, "ticket_id", rows)
    logger.info("tickets_imported", extra={"rows_read": len(rows), "rows_inserted": inserted})
    return ImportResult(len(rows), inserted)


def import_shipment_events(session_factory: sessionmaker[Session], path: Path) -> ImportResult:
    """Fill orders.shipped_at from a dispatch-events file (order_id, shipped_at, source).

    Only empty dispatch dates are filled, so re-running never overwrites newer data. Rows for
    unknown orders, or dispatched before the order was created, are rejected.
    """
    rows = _read_csv(path)
    events = {}
    for row in rows:
        shipped_at = to_business_time(datetime.fromisoformat(row["shipped_at"].strip()))
        events[row["order_id"].strip().upper()] = shipped_at
    updated = 0
    with session_factory.begin() as session:
        orders = session.scalars(select(Order).where(Order.order_id.in_(list(events)))).all()
        found = {o.order_id: o for o in orders}
        unknown = sorted(set(events) - set(found))
        if unknown:
            raise ValueError(f"shipment events for unknown orders: {unknown[:5]}")
        for order_id, shipped_at in events.items():
            order = found[order_id]
            if shipped_at < order.created_at:
                raise ValueError(f"order {order_id} dispatched before it was created")
            if order.shipped_at is None:
                order.shipped_at = shipped_at
                updated += 1
    logger.info("shipment_events_imported", extra={"rows_read": len(rows), "rows_updated": updated})
    return ImportResult(len(rows), updated)


def is_empty(session_factory: sessionmaker[Session]) -> bool:
    with session_factory() as session:
        return not session.scalar(select(func.count()).select_from(Order))


SHIPMENT_EVENTS_FILE = "shipment_events.csv"


def seed_from_csv(
    session_factory: sessionmaker[Session], data_dir: Path
) -> dict[str, ImportResult]:
    results = {
        "orders": import_orders(session_factory, data_dir / "orders.csv"),
        "tickets": import_tickets(session_factory, data_dir / "tickets.csv"),
    }
    if (data_dir / SHIPMENT_EVENTS_FILE).exists():
        results["shipment_events"] = import_shipment_events(
            session_factory, data_dir / SHIPMENT_EVENTS_FILE
        )
    return results
