"""Create the SQLite schema and import data/orders.csv + data/tickets.csv.

Safe to run repeatedly: existing order_id / ticket_id rows are skipped.

Usage (from backend/):  python -m scripts.init_db [--reset]
"""

import argparse

from app.core.config import get_settings
from app.db.base import Base
from app.db.init_db import create_schema, seed_from_csv
from app.db.session import build_engine, build_session_factory


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialise and seed the database")
    parser.add_argument("--reset", action="store_true", help="drop all tables first")
    args = parser.parse_args()

    settings = get_settings()
    engine = build_engine(settings.database_url)
    if args.reset:
        Base.metadata.drop_all(engine)
    create_schema(engine)
    orders, tickets = seed_from_csv(build_session_factory(engine), settings.data_dir)
    print(
        f"orders: read={orders.rows_read} inserted={orders.rows_inserted} "
        f"skipped_duplicates={orders.duplicates_skipped}"
    )
    print(
        f"tickets: read={tickets.rows_read} inserted={tickets.rows_inserted} "
        f"skipped_duplicates={tickets.duplicates_skipped}"
    )


if __name__ == "__main__":
    main()
