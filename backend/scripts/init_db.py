"""Migrate the database to the latest schema and import the demo CSVs.

Safe to run repeatedly: existing order_id / ticket_id rows are skipped and dispatch dates are
only filled where empty. For other operations (status, backup, rollback) use scripts/db.py.

Usage (from backend/):  python -m scripts.init_db
"""

from app.core.config import get_settings
from app.db.init_db import seed_from_csv
from app.db.migrations import upgrade
from app.db.session import build_engine, build_session_factory


def main() -> None:
    settings = get_settings()
    if settings.is_production:
        raise SystemExit("refusing to load demo CSV data into a production database")
    engine = build_engine(settings.database_url)
    upgrade(engine)
    for name, result in seed_from_csv(build_session_factory(engine), settings.data_dir).items():
        print(f"{name}: read={result.rows_read} applied={result.rows_inserted}")


if __name__ == "__main__":
    main()
