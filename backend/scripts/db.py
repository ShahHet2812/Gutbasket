"""Database operations (run from backend/ with the virtualenv active).

  python scripts/db.py status                   # current vs head migration
  python scripts/db.py upgrade                  # backup (SQLite file) then migrate to head
  python scripts/db.py downgrade 0001 --yes     # roll back (drops data added by later revisions)
  python scripts/db.py backup [PATH]            # consistent SQLite copy
  python scripts/db.py restore PATH --yes       # replace the database with a backup (stop the app first)
  python scripts/db.py seed                     # import data/*.csv (idempotent; demo data only)

The database is DATABASE_URL from the environment / backend/.env.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.core.shared import purge_expired  # noqa: E402
from app.db import migrations  # noqa: E402
from app.db.init_db import seed_from_csv  # noqa: E402
from app.db.session import build_engine, build_session_factory  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Brew database operations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    up = sub.add_parser("upgrade")
    up.add_argument("revision", nargs="?", default="head")
    up.add_argument("--no-backup", action="store_true")
    down = sub.add_parser("downgrade")
    down.add_argument("revision")
    down.add_argument("--yes", action="store_true")
    backup = sub.add_parser("backup")
    backup.add_argument("path", nargs="?", type=Path)
    restore = sub.add_parser("restore")
    restore.add_argument("path", type=Path)
    restore.add_argument("--yes", action="store_true")
    sub.add_parser("seed")
    sub.add_parser("expire-runtime")
    args = parser.parse_args()

    settings = get_settings()
    url = settings.database_url
    if args.command == "restore":
        if not args.yes:
            sys.exit("restore replaces the database file; re-run with --yes")
        migrations.restore_sqlite(args.path, url)
        print(f"restored {args.path}")
        return
    if args.command == "backup":
        print(f"backup written to {migrations.backup_sqlite(url, args.path)}")
        return

    engine = build_engine(url)
    try:
        if args.command == "status":
            print(json.dumps(migrations.migration_state(engine)))
        elif args.command == "upgrade":
            path = migrations.sqlite_path(url)
            if not args.no_backup and path is not None and path.exists():
                print(f"backup written to {migrations.backup_sqlite(url)}")
            migrations.upgrade(engine, args.revision)
            print(json.dumps(migrations.migration_state(engine)))
        elif args.command == "downgrade":
            if not args.yes:
                sys.exit(
                    "downgrade can drop columns and their data; back up, then re-run with --yes"
                )
            migrations.downgrade(engine, args.revision)
            print(json.dumps(migrations.migration_state(engine)))
        elif args.command == "expire-runtime":
            purge_expired(engine)
        elif args.command == "seed":
            if settings.is_production:
                sys.exit("refusing to load demo CSV data into a production database")
            for name, result in seed_from_csv(
                build_session_factory(engine), settings.data_dir
            ).items():
                print(f"{name}: read={result.rows_read} applied={result.rows_inserted}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
