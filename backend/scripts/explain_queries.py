"""Print SQLite query plans for the dashboard's hot queries.

Usage (from backend/):  python scripts/explain_queries.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402

QUERIES: dict[str, str] = {
    "order by id": "SELECT * FROM orders WHERE order_id = 'DB10233'",
    "order by AWB": "SELECT * FROM orders WHERE awb = 'DL883201'",
    "customer history (newest first)": (
        "SELECT * FROM orders WHERE customer_phone = '9876500011' ORDER BY created_at DESC"
    ),
    "delayed shipments": (
        "SELECT * FROM orders WHERE status = 'shipped' AND created_at < '2026-11-20 18:00:00' "
        "ORDER BY created_at"
    ),
    "open tickets per customer": (
        "SELECT customer_phone, count(*) FROM tickets WHERE status = 'open' "
        "GROUP BY customer_phone HAVING count(*) > 1"
    ),
    "open tickets for one customer": (
        "SELECT count(*) FROM tickets WHERE customer_phone = '9876500011' AND status = 'open'"
    ),
}


def explain(conn, sql: str) -> list[str]:
    return [row[-1] for row in conn.execute(text(f"EXPLAIN QUERY PLAN {sql}"))]


def main() -> None:
    engine = build_engine(get_settings().database_url)
    with engine.connect() as conn:
        for name, sql in QUERIES.items():
            print(f"{name}:")
            for step in explain(conn, sql):
                print(f"    {step}")


if __name__ == "__main__":
    main()
