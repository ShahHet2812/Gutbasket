"""Print SQLite query plans for the hot queries, using the same ordering the app uses.

Usage (from backend/):  python scripts/explain_queries.py [--database-url URL]

Every plan should show an index SEARCH and no "USE TEMP B-TREE FOR ORDER BY" for the
history, delayed and ticket-queue queries (tests/test_data_import.py checks this).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402

QUERIES: dict[str, str] = {
    "order by id": "SELECT * FROM orders WHERE order_id = 'DB10233'",
    "orders by AWB (disambiguation)": (
        "SELECT * FROM orders WHERE awb = 'DL883201' ORDER BY created_at DESC, order_id DESC LIMIT 10"
    ),
    "customer history (newest first, ties by order_id)": (
        "SELECT * FROM orders WHERE customer_phone = '9876500011' "
        "ORDER BY created_at DESC, order_id DESC"
    ),
    "delayed shipments (first page)": (
        "SELECT * FROM orders WHERE status = 'shipped' AND shipped_at IS NOT NULL "
        "AND shipped_at < '2026-11-20 18:00:00.000000' ORDER BY shipped_at, order_id LIMIT 26"
    ),
    "delayed shipments (keyset page)": (
        "SELECT * FROM orders WHERE status = 'shipped' AND shipped_at IS NOT NULL "
        "AND shipped_at < '2026-11-20 18:00:00.000000' AND (shipped_at > '2026-11-01 00:00:00.000000' "
        "OR (shipped_at = '2026-11-01 00:00:00.000000' AND order_id > 'DB10500')) "
        "ORDER BY shipped_at, order_id LIMIT 26"
    ),
    "dispatch date unavailable": (
        "SELECT count(*) FROM orders WHERE status = 'shipped' AND shipped_at IS NULL"
    ),
    "latest order per phone (ticket queue)": (
        "SELECT orders.* FROM orders JOIN (SELECT id, row_number() OVER (PARTITION BY "
        "customer_phone ORDER BY created_at DESC, order_id DESC) AS rank FROM orders "
        "WHERE customer_phone IN ('9876500011', '9876500033')) AS ranked "
        "ON orders.id = ranked.id WHERE ranked.rank = 1"
    ),
    "open ticket queue (keyset page)": (
        "SELECT * FROM tickets WHERE status = 'open' AND (created_at < '2026-11-26 12:00:00.000000' "
        "OR (created_at = '2026-11-26 12:00:00.000000' AND ticket_id < 'T600')) "
        "ORDER BY created_at DESC, ticket_id DESC LIMIT 26"
    ),
    "open tickets per customer": (
        "SELECT customer_phone, count(*) FROM tickets WHERE status = 'open' "
        "GROUP BY customer_phone HAVING count(*) > 1"
    ),
    "open tickets for one customer": (
        "SELECT count(*) FROM tickets WHERE customer_phone = '9876500011' AND status = 'open'"
    ),
}


def explain(conn, sql: str) -> list[str]:  # type: ignore[no-untyped-def]
    return [row[-1] for row in conn.execute(text(f"EXPLAIN QUERY PLAN {sql}"))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database-url", default=get_settings().database_url)
    args = parser.parse_args()
    engine = build_engine(args.database_url)
    with engine.connect() as conn:
        for name, sql in QUERIES.items():
            print(f"{name}:")
            for step in explain(conn, sql):
                print(f"    {step}")


if __name__ == "__main__":
    main()
