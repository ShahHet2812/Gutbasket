import csv
import hashlib
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.core.config import REPO_ROOT
from app.db.init_db import (
    create_schema,
    import_orders,
    import_shipment_events,
    import_tickets,
    seed_from_csv,
)
from app.db.session import build_engine, build_session_factory
from app.models import Order, Ticket
from scripts.generate_data import ORIGINAL_ORDERS, ORIGINAL_TICKETS, SNAPSHOT_AT, generate

DATA = REPO_ROOT / "data"


@pytest.fixture
def empty_db():
    engine = build_engine("sqlite://")
    create_schema(engine)
    yield engine, build_session_factory(engine)
    engine.dispose()


def test_schema_creates_tables_and_indexes(empty_db) -> None:
    engine, _ = empty_db
    insp = inspect(engine)
    assert {"orders", "tickets"} <= set(insp.get_table_names())
    order_idx = {i["name"]: i["column_names"] for i in insp.get_indexes("orders")}
    ticket_idx = {i["name"]: i["column_names"] for i in insp.get_indexes("tickets")}
    assert order_idx["ix_orders_order_id"] == ["order_id"]
    assert order_idx["ix_orders_awb"] == ["awb"]
    assert order_idx["ix_orders_phone_created_order"] == [
        "customer_phone",
        "created_at",
        "order_id",
    ]
    assert order_idx["ix_orders_status_shipped"] == ["status", "shipped_at", "order_id"]
    assert ticket_idx["ix_tickets_ticket_id"] == ["ticket_id"]
    assert ticket_idx["ix_tickets_phone_status"] == ["customer_phone", "status"]


def test_hot_queries_use_indexes_not_table_scans(empty_db) -> None:
    from scripts.explain_queries import QUERIES, explain

    engine, factory = empty_db
    seed_from_csv(factory, DATA)
    with engine.connect() as conn:
        conn.exec_driver_sql("ANALYZE")
        for name, sql in QUERIES.items():
            plan = explain(conn, sql)
            assert any("USING" in step and "INDEX" in step for step in plan), (name, plan)
            # Table scans only; "SCAN (subquery-N)" reads a window result already built from an index.
            full_scans = [
                s
                for s in plan
                if s.startswith(("SCAN orders", "SCAN tickets")) and "INDEX" not in s
            ]
            assert not full_scans, (name, plan)
            # Sorted straight from the index: no temporary B-tree for ORDER BY.
            if name.startswith(("customer history", "delayed shipments", "open ticket queue")):
                assert not any("TEMP B-TREE" in s for s in plan), (name, plan)


def test_shipment_events_fill_dispatch_dates_once(empty_db) -> None:
    _, factory = empty_db
    import_orders(factory, DATA / "orders.csv")
    first = import_shipment_events(factory, DATA / "shipment_events.csv")
    again = import_shipment_events(factory, DATA / "shipment_events.csv")
    assert first.rows_inserted == first.rows_read > 900
    assert again.rows_inserted == 0
    with factory() as s:
        db10231 = s.scalar(select(Order).where(Order.order_id == "DB10231"))
        assert db10231 is not None and db10231.shipped_at is None  # originals: never given


def test_shipment_events_reject_dispatch_before_creation(empty_db, tmp_path: Path) -> None:
    _, factory = empty_db
    import_orders(factory, DATA / "orders.csv")
    bad = tmp_path / "events.csv"
    bad.write_text("order_id,shipped_at,source\nDB10235,2026-08-01T00:00:00,test\n")
    with pytest.raises(ValueError, match="before it was created"):
        import_shipment_events(factory, bad)
    unknown = tmp_path / "unknown.csv"
    unknown.write_text("order_id,shipped_at,source\nDB99999,2026-11-01T00:00:00,test\n")
    with pytest.raises(ValueError, match="unknown orders"):
        import_shipment_events(factory, unknown)


def test_database_rejects_dispatch_before_creation(empty_db) -> None:
    _, factory = empty_db
    with pytest.raises(IntegrityError), factory.begin() as s:
        s.add(
            Order(
                order_id="DB1", customer_phone="9000000001", customer_name="X",
                created_at=datetime(2026, 11, 2), shipped_at=datetime(2026, 11, 1),
                status="shipped", pincode="1", items="x", total=1,
            )
        )  # fmt: skip


def test_aware_csv_timestamps_are_stored_as_india_time(empty_db, tmp_path: Path) -> None:
    _, factory = empty_db
    path = tmp_path / "orders.csv"
    path.write_text(
        "order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total\n"
        "DB1,9000000001,X,2026-11-01T04:30:00+00:00,packed,,,560034,Beans 250g x1,448\n"
    )
    import_orders(factory, path)
    with factory() as s:
        assert s.scalar(select(Order.created_at)) == datetime(2026, 11, 1, 10, 0)


def test_csv_import_loads_all_rows(empty_db) -> None:
    _, factory = empty_db
    orders = import_orders(factory, DATA / "orders.csv")
    tickets = import_tickets(factory, DATA / "tickets.csv")
    assert orders.rows_inserted == orders.rows_read == 1000
    assert tickets.rows_inserted == tickets.rows_read > 100


def test_duplicate_import_is_skipped(empty_db) -> None:
    _, factory = empty_db
    import_orders(factory, DATA / "orders.csv")
    again = import_orders(factory, DATA / "orders.csv")
    assert again.rows_inserted == 0
    assert again.duplicates_skipped == 1000
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(Order)) == 1000


def test_import_is_transactional(empty_db, tmp_path: Path) -> None:
    _, factory = empty_db
    bad = tmp_path / "orders.csv"
    with (DATA / "orders.csv").open(encoding="utf-8") as src:
        lines = src.readlines()[:6]
    lines.append("DB99999,not-a-phone,X,2026-11-01T10:00:00,packed,,,560034,Beans 250g x1,448\n")
    bad.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(ValueError):
        import_orders(factory, bad)
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(Order)) == 0


def test_original_records_preserved(empty_db) -> None:
    _, factory = empty_db
    import_orders(factory, DATA / "orders.csv")
    import_tickets(factory, DATA / "tickets.csv")
    with factory() as s:
        for row in ORIGINAL_ORDERS:
            o = s.scalar(select(Order).where(Order.order_id == row[0]))
            assert o is not None
            assert (o.customer_phone, o.customer_name, o.status) == (row[1], row[2], row[4])
            assert o.created_at == datetime.fromisoformat(row[3])
            assert (o.courier or "", o.awb or "", o.items, o.total) == (
                row[5],
                row[6],
                row[8],
                int(row[9]),
            )
        for row in ORIGINAL_TICKETS:
            t = s.scalar(select(Ticket).where(Ticket.ticket_id == row[0]))
            assert t is not None
            assert (t.customer_phone, t.message, t.status) == (row[1], row[4], row[5])


def test_original_orders_remain_latest_for_their_customers() -> None:
    rows = list(csv.DictReader((DATA / "orders.csv").open(encoding="utf-8")))
    latest: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: r["created_at"]):
        latest[r["customer_phone"]] = r
    assert latest["9876500011"]["order_id"] == "DB10233"
    assert latest["9876500033"]["order_id"] == "DB10234"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_generator_is_deterministic_and_matches_committed_data(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    assert generate(a)[0] == 1000
    generate(b)
    for name in ("orders.csv", "tickets.csv", "shipment_events.csv"):
        assert _digest(a / name) == _digest(b / name)
        assert _digest(a / name) == _digest(DATA / name)


def test_shipment_fixture_is_consistent_with_orders() -> None:
    orders = {
        o["order_id"]: o for o in csv.DictReader((DATA / "orders.csv").open(encoding="utf-8"))
    }
    events = list(csv.DictReader((DATA / "shipment_events.csv").open(encoding="utf-8")))
    assert {e["source"] for e in events} == {"generated_fixture"}
    assert len({e["order_id"] for e in events}) == len(events)
    original_ids = {row[0] for row in ORIGINAL_ORDERS}
    for e in events:
        order = orders[e["order_id"]]
        assert e["order_id"] not in original_ids
        assert order["status"] != "packed"
        created = datetime.fromisoformat(order["created_at"])
        assert created <= datetime.fromisoformat(e["shipped_at"]) <= SNAPSHOT_AT
    shipped = [o for o in orders.values() if o["status"] == "shipped"]
    with_event = {e["order_id"] for e in events}
    assert any(o["order_id"] not in with_event for o in shipped)  # unknown dispatch exists


def test_generated_dataset_covers_required_cases() -> None:
    orders = list(csv.DictReader((DATA / "orders.csv").open(encoding="utf-8")))
    tickets = list(csv.DictReader((DATA / "tickets.csv").open(encoding="utf-8")))
    statuses = Counter(o["status"] for o in orders)
    assert all(statuses[s] >= 15 for s in ("packed", "shipped", "delivered", "returned"))
    old_shipped = [
        o for o in orders
        if o["status"] == "shipped"
        and datetime.fromisoformat(o["created_at"]) < SNAPSHOT_AT - timedelta(days=7)
    ]  # fmt: skip
    assert len(old_shipped) >= 10
    per_customer = Counter(o["customer_phone"] for o in orders)
    assert sum(1 for n in per_customer.values() if n > 1) >= 50
    assert max(per_customer.values()) <= 25  # no single customer dominates
    shipped = [o for o in orders if o["status"] == "shipped"]
    assert any(not o["courier"] for o in shipped)
    assert any(o["courier"] and not o["awb"] for o in shipped)
    awbs = [o["awb"] for o in orders if o["awb"]]
    assert len(awbs) == len(set(awbs))
    assert len({o["order_id"] for o in orders}) == 1000
    open_per_customer = Counter(t["customer_phone"] for t in tickets if t["status"] == "open")
    assert sum(1 for n in open_per_customer.values() if n > 1) >= 5
    assert all(datetime.fromisoformat(o["created_at"]) <= SNAPSHOT_AT for o in orders)
