"""Scale check: 100,000 synthetic orders in a throwaway SQLite file.

Data is skewed on purpose: one customer with 500 orders, 50 with 50 each, a long tail of
small customers, 1% exact created_at ties within a customer, a few AWBs shared by two
customers, shipped orders without a dispatch date or AWB, and lookups that miss.

Two layers are timed separately:
  db    repository calls on a fresh session (SQL + ORM mapping, no HTTP)
  http  the FastAPI app in process via TestClient (routing, auth, services, serialisation;
        no network or proxy)
Each case reports median and p95 milliseconds and the SQL statements per call. Query plans
for the hot queries are included. Nothing here touches backend/daily_brew.db.

Usage (from backend/):  python scripts/bench_100k.py [--orders 100000] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlalchemy  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event, insert  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.db import migrations  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.order import Order  # noqa: E402
from app.models.ticket import Ticket  # noqa: E402
from app.repositories.order_repository import OrderRepository  # noqa: E402
from app.repositories.ticket_repository import TicketRepository  # noqa: E402
from app.utils.clock import fixed_clock  # noqa: E402
from scripts.explain_queries import QUERIES, explain  # noqa: E402

AS_OF = datetime(2026, 11, 27, 18, 0)
CUTOFF = AS_OF - timedelta(days=7)
COURIERS = ["Delhivery", "BlueDart", "XpressBees", "Ecom Express"]
CHANNELS = ["whatsapp", "email", "phone", "instagram"]
WHALE = "9000000000"
MISS_PHONE = "9999999999"


def phone(i: int) -> str:
    return f"9{i:09d}"


def build_rows(n_orders: int, n_tickets: int, seed: int) -> tuple[list[dict], list[dict], dict]:
    rng = random.Random(seed)
    owners = [WHALE] * 500
    for h in range(1, 51):
        owners += [phone(h)] * 50
    tail = max(1, (n_orders - len(owners)) // 5)
    owners += [phone(100 + rng.randrange(tail)) for _ in range(n_orders - len(owners))]
    rng.shuffle(owners)

    orders: list[dict] = []
    last_for_phone: dict[str, datetime] = {}
    stats = {"ties": 0, "shared_awb": 0, "dispatch_unknown": 0, "missing_awb": 0}
    for i, owner in enumerate(owners):
        created = AS_OF - timedelta(minutes=rng.randrange(2 * 365 * 24 * 60))
        if owner in last_for_phone and rng.random() < 0.01:
            created = last_for_phone[owner]
            stats["ties"] += 1
        last_for_phone[owner] = created
        age_days = (AS_OF - created).days
        if age_days < 2:
            status = "packed"
        elif age_days < 30:
            status = rng.choices(["shipped", "delivered"], [0.6, 0.4])[0]
        else:
            status = rng.choices(["delivered", "returned", "shipped"], [0.93, 0.065, 0.005])[0]
        shipped_at = None
        courier = awb = None
        if status != "packed":
            courier = rng.choice(COURIERS)
            awb = f"AW{i:09d}"
            dispatch = created + timedelta(hours=rng.randrange(1, 72))
            shipped_at = min(dispatch, AS_OF)
            if status == "shipped" and rng.random() < 0.05:
                shipped_at = None
                stats["dispatch_unknown"] += 1
            if status == "shipped" and rng.random() < 0.02:
                awb = None
                stats["missing_awb"] += 1
        orders.append(
            {
                "order_id": f"DB{1_000_000 + i}",
                "customer_phone": owner,
                "customer_name": f"Customer {owner[-4:]}",
                "created_at": created,
                "status": status,
                "courier": courier,
                "awb": awb,
                "pincode": f"{560000 + rng.randrange(100)}",
                "items": "Cold Brew 6-pack x1",
                "total": 540,
                "shipped_at": shipped_at,
            }
        )
    # A few AWBs reused by a different customer's order (seen in the real courier data).
    with_awb = [o for o in orders if o["awb"]]
    for a, b in zip(with_awb[::5000], with_awb[1::5000], strict=False):
        if a["customer_phone"] != b["customer_phone"]:
            b["awb"] = a["awb"]
            stats["shared_awb"] += 1

    tickets = []
    for t in range(n_tickets):
        owner = rng.choice(owners)
        tickets.append(
            {
                "ticket_id": f"T{1_000_000 + t}",
                "customer_phone": owner,
                "created_at": AS_OF - timedelta(minutes=rng.randrange(60 * 24 * 60)),
                "channel": rng.choice(CHANNELS),
                "message": "where is my order?",
                "status": "open" if rng.random() < 0.15 else "closed",
            }
        )
    awb_counts = Counter(o["awb"] for o in with_awb)
    shared = next(awb for awb, n in awb_counts.items() if n > 1)
    probes = {
        "typical_phone": next(
            o["customer_phone"] for o in orders if o["customer_phone"].startswith("90000001")
        ),
        "order_id": orders[n_orders // 2]["order_id"],
        "unique_awb": next(o["awb"] for o in orders if o["awb"] and o["awb"] != shared),
        "shared_awb": shared,
        "ticket_id": tickets[0]["ticket_id"],
    }
    return orders, tickets, {**stats, **probes}


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(pct / 100 * (len(ordered) - 1)))]


def measure(fn: Callable[[], Any], counter: list[int], repeat: int, warmup: int) -> dict[str, Any]:
    for _ in range(warmup):
        fn()
    timings, counts, size = [], [], 0
    for _ in range(repeat):
        before = counter[0]
        started = time.perf_counter()
        size = fn()
        timings.append((time.perf_counter() - started) * 1000)
        counts.append(counter[0] - before)
    return {
        "median_ms": round(statistics.median(timings), 2),
        "p95_ms": round(percentile(timings, 95), 2),
        "queries": max(counts),
        "rows": size,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--orders", type=int, default=100_000)
    parser.add_argument("--tickets", type=int, default=20_000)
    parser.add_argument("--repeat", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--json", type=Path, help="also write results here")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{Path(tmp) / 'bench100k.db'}"
        engine = build_engine(url)
        started = time.perf_counter()
        migrations.upgrade(engine)
        orders, tickets, info = build_rows(args.orders, args.tickets, args.seed)
        with engine.begin() as conn:
            conn.execute(insert(Order), orders)
            conn.execute(insert(Ticket), tickets)
        build_s = round(time.perf_counter() - started, 1)
        db_bytes = (Path(tmp) / "bench100k.db").stat().st_size

        counter = [0]

        def count(*_a: Any, **_k: Any) -> None:
            counter[0] += 1

        event.listen(engine, "before_cursor_execute", count)
        factory = sessionmaker(bind=engine)

        def db(fn: Callable[[OrderRepository, TicketRepository], Any]) -> Callable[[], int]:
            def run() -> int:
                with factory() as session:
                    result = fn(OrderRepository(session), TicketRepository(session))
                    return len(result) if hasattr(result, "__len__") else 1

            return run

        with factory() as s:
            skipped_delayed = OrderRepository(s).list_delayed(CUTOFF, None, 2000)
            skipped_tickets = TicketRepository(s).list_filtered("open", None, None, 2000)
            deep_delayed, deep_ticket = skipped_delayed[-1], skipped_tickets[-1]
            assert deep_delayed.shipped_at is not None  # delayed means dispatched
            delayed_cursor = (deep_delayed.shipped_at, deep_delayed.order_id)
            queue_phones = [
                t.customer_phone for t in TicketRepository(s).list_filtered("open", None, None, 25)
            ]
            delayed_total = OrderRepository(s).count_delayed(CUTOFF)
            open_total = TicketRepository(s).count_open()
        r, w = args.repeat, args.warmup
        db_cases = {
            "history: 500-order customer": db(lambda o, _t: o.list_for_phone(WHALE, 500)),
            "history: typical customer": db(
                lambda o, _t: o.list_for_phone(info["typical_phone"], 25)
            ),
            "history: unknown phone (miss)": db(lambda o, _t: o.list_for_phone(MISS_PHONE, 25)),
            "order by id: hit": db(lambda o, _t: [o.get_by_order_id(info["order_id"])]),
            "order by id: miss": db(lambda o, _t: [] if o.get_by_order_id("DB0") is None else [1]),
            "AWB: unique": db(lambda o, _t: o.list_by_awb(info["unique_awb"])),
            "AWB: shared by two customers": db(lambda o, _t: o.list_by_awb(info["shared_awb"])),
            "delayed: first page (26)": db(lambda o, _t: o.list_delayed(CUTOFF, None, 26)),
            f"delayed: page after {len(skipped_delayed):,} rows": db(
                lambda o, _t: o.list_delayed(CUTOFF, delayed_cursor, 26)
            ),
            "delayed: count": db(lambda o, _t: [o.count_delayed(CUTOFF)]),
            "needing attention: count": db(lambda o, _t: [o.count_needing_attention(CUTOFF)]),
            "latest order for 25 queue phones": db(lambda o, _t: o.latest_for_phones(queue_phones)),
            "tickets: open, first page (26)": db(
                lambda _o, t: t.list_filtered("open", None, None, 26)
            ),
            f"tickets: open, page after {len(skipped_tickets):,} rows": db(
                lambda _o, t: t.list_filtered(
                    "open", None, (deep_ticket.created_at, deep_ticket.ticket_id), 26
                )
            ),
            "customers with multiple open tickets": db(
                lambda _o, t: t.customers_with_multiple_open(0, 10)
            ),
        }
        db_results = {name: measure(fn, counter, r, w) for name, fn in db_cases.items()}

        settings = Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="test",
            database_url=url,
            auto_seed=False,
            llm_provider="mock",
            log_level="WARNING",
        )
        app = create_app(settings, clock=fixed_clock(AS_OF))
        event.listen(app.state.engine, "before_cursor_execute", count)
        http_results: dict[str, Any] = {}
        with TestClient(app) as client:

            def cursor_after(path: str, pages: int) -> tuple[str, int]:
                """Follow next_cursor up to `pages` times; return the last cursor and rows skipped."""
                cursor, skipped = None, 0
                for _ in range(pages):
                    body = client.get(path + (f"&cursor={cursor}" if cursor else "")).json()
                    if not body["next_cursor"]:
                        break
                    cursor, skipped = body["next_cursor"], skipped + len(body["items"])
                return str(cursor), skipped

            deep_d, skip_d = cursor_after("/api/orders/flags/delayed?limit=100", 20)
            deep_t, skip_t = cursor_after("/api/tickets?status=open&limit=100", 20)
            routes = {
                "search: 500-order customer (first 25)": f"/api/orders/search?q={WHALE}",
                "search: typical customer": f"/api/orders/search?q={info['typical_phone']}",
                "search: unknown phone (miss)": f"/api/orders/search?q={MISS_PHONE}",
                "search: order id": f"/api/orders/search?q={info['order_id']}",
                "search: shared AWB (candidates)": f"/api/orders/search?q={info['shared_awb']}&type=awb",
                "delayed: first page": "/api/orders/flags/delayed",
                f"delayed: page after {skip_d:,} rows": f"/api/orders/flags/delayed?cursor={deep_d}",
                "tickets: open, first page": "/api/tickets?status=open",
                f"tickets: open, page after {skip_t:,} rows": f"/api/tickets?status=open&cursor={deep_t}",
                "suggested reply": f"/api/tickets/{info['ticket_id']}/suggested-reply",
                "dashboard stats": "/api/dashboard/stats",
                "dashboard analytics": "/api/dashboard/analytics",
                "customers with multiple open tickets": "/api/tickets/flags/multiple-open",
            }

            def call(path: str) -> Callable[[], int]:
                def run() -> int:
                    response = client.get(path)
                    if response.status_code != 200:
                        raise SystemExit(
                            f"{path} returned {response.status_code}: {response.text[:200]}"
                        )
                    body = response.json()
                    for key in ("items", "orders", "candidates"):
                        if isinstance(body, dict) and body.get(key):
                            return len(body[key])
                    return 1

                return run

            http_results = {
                name: measure(call(path), counter, r, w) for name, path in routes.items()
            }

        with engine.connect() as conn:
            plans = {name: explain(conn, sql) for name, sql in QUERIES.items()}

    report = {
        "machine": f"{platform.system()} {platform.release()} {platform.machine()}",
        "python": platform.python_version(),
        "sqlalchemy": sqlalchemy.__version__,
        "sqlite": sqlite3.sqlite_version,
        "orders": args.orders,
        "tickets": args.tickets,
        "seed": args.seed,
        "repeat": r,
        "warmup": w,
        "build_seconds": build_s,
        "db_megabytes": round(db_bytes / 1_000_000, 1),
        "data": {**info, "delayed_total": delayed_total, "open_tickets": open_total},
        "db": db_results,
        "http": http_results,
        "plans": plans,
    }

    print(
        f"{report['machine']}, Python {report['python']}: {args.orders:,} orders, {args.tickets:,} "
        f"tickets, built in {build_s}s ({report['db_megabytes']} MB); {r} runs after {w} warm-up"
    )
    for layer in ("db", "http"):
        print(f"\n{layer:45} {'median ms':>10} {'p95 ms':>8} {'queries':>8} {'rows':>6}")
        for name, m in report[layer].items():
            print(
                f"{name:45} {m['median_ms']:>10} {m['p95_ms']:>8} {m['queries']:>8} {m['rows']:>6}"
            )
    print("\nplans:")
    for name, steps in plans.items():
        print(f"  {name}: {' | '.join(steps)}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
