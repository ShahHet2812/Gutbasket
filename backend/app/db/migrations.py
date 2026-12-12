"""Schema migrations (Alembic) and SQLite backup/restore.

Production never migrates at startup: run `python scripts/db.py upgrade` as a release step,
after `python scripts/db.py backup`. The demo (APP_ENV=demo, AUTO_MIGRATE=true) upgrades
on startup for a one-command local run, backing up an existing file database first.
"""

import logging
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect

from app.core.config import BACKEND_DIR

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = BACKEND_DIR / "migrations"
# Databases created by the pre-Alembic create_all() startup have exactly this schema.
LEGACY_REVISION = "0001"


def _config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    return cfg


def head_revision() -> str:
    head = ScriptDirectory.from_config(_config()).get_current_head()
    assert head is not None
    return head


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def _is_legacy(engine: Engine) -> bool:
    tables = set(inspect(engine).get_table_names())
    return "orders" in tables and "alembic_version" not in tables


def _run(engine: Engine, fn: Any, revision: str) -> None:
    cfg = _config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        fn(cfg, revision)


def upgrade(engine: Engine, revision: str = "head") -> None:
    if _is_legacy(engine):
        logger.info("adopting_legacy_schema", extra={"revision": LEGACY_REVISION})
        _run(engine, command.stamp, LEGACY_REVISION)
    _run(engine, command.upgrade, revision)


def downgrade(engine: Engine, revision: str) -> None:
    _run(engine, command.downgrade, revision)


def migration_state(engine: Engine) -> dict[str, Any]:
    head = head_revision()
    try:
        current = current_revision(engine)
    except Exception:  # noqa: BLE001 - reported as unknown, never leaked
        return {"status": "unknown", "current": None, "head": head}
    if current is None:
        status = "legacy_unversioned" if _is_legacy(engine) else "uninitialised"
    else:
        status = "current" if current == head else "behind"
    return {"status": status, "current": current, "head": head}


def sqlite_path(database_url: str) -> Path | None:
    """The file behind a sqlite:/// URL, or None for in-memory or non-SQLite databases."""
    prefix = "sqlite:///"
    if not database_url.startswith(prefix) or ":memory:" in database_url:
        return None
    return Path(database_url[len(prefix) :])


def backup_sqlite(database_url: str, destination: Path | None = None) -> Path:
    """Consistent online copy using SQLite's backup API (safe while the app is running)."""
    source = sqlite_path(database_url)
    if source is None or not source.exists():
        raise ValueError("backup needs an existing SQLite file database")
    if destination is None:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        destination = source.with_name(f"{source.stem}.backup-{stamp}{source.suffix}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)
    return destination


def restore_sqlite(backup: Path, database_url: str) -> None:
    """Replace the database file with a backup. Stop the app first."""
    target = sqlite_path(database_url)
    if target is None:
        raise ValueError("restore needs a SQLite file database URL")
    with sqlite3.connect(backup) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("backup failed its integrity check")
    tmp = target.with_suffix(target.suffix + ".restoring")
    shutil.copyfile(backup, tmp)
    tmp.replace(target)
