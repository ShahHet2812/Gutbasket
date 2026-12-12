"""Migrations run only against throwaway databases (in-memory or pytest tmp_path)."""

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import func, inspect, select, text

from app.core.config import BACKEND_DIR, REPO_ROOT
from app.db import migrations
from app.db.base import Base
from app.db.init_db import import_orders, import_tickets, seed_from_csv
from app.db.session import build_engine, build_session_factory
from app.models import Order

DATA = REPO_ROOT / "data"


def test_upgrade_from_empty_matches_the_models() -> None:
    engine = build_engine("sqlite://")
    migrations.upgrade(engine)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
    assert migrations.migration_state(engine)["status"] == "current"


def test_legacy_database_is_adopted_without_losing_rows() -> None:
    engine = build_engine("sqlite://")
    migrations.upgrade(engine, "0001")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE alembic_version"))  # as created by the old create_all()
    factory = build_session_factory(engine)
    # Old schema has no shipped_at column; import through raw SQL-compatible columns.
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO orders (order_id, customer_phone, customer_name, created_at, status, "
                "pincode, items, total) VALUES ('DB1', '9000000001', 'X', '2026-11-01 10:00:00.000000', "
                "'shipped', '560034', 'Beans', 448)"
            )
        )
    assert migrations.migration_state(engine)["status"] == "legacy_unversioned"
    migrations.upgrade(engine)
    assert migrations.migration_state(engine)["status"] == "current"
    with factory() as s:
        order = s.scalar(select(Order))
        assert order is not None and order.order_id == "DB1" and order.shipped_at is None


def test_downgrade_and_upgrade_round_trip() -> None:
    engine = build_engine("sqlite://")
    migrations.upgrade(engine)
    factory = build_session_factory(engine)
    import_orders(factory, DATA / "orders.csv")
    import_tickets(factory, DATA / "tickets.csv")
    migrations.downgrade(engine, "0001")
    columns = {c["name"] for c in inspect(engine).get_columns("orders")}
    assert "shipped_at" not in columns
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM orders")) == 1000
    migrations.upgrade(engine)
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(Order)) == 1000


def _db_cli(url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DATABASE_URL": url, "APP_ENV": "test"}
    return subprocess.run(
        [sys.executable, "scripts/db.py", *args], cwd=BACKEND_DIR, env=env,
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip


def test_backup_and_restore_rehearsal(tmp_path: Path) -> None:
    db = tmp_path / "rehearsal.db"
    url = f"sqlite:///{db}"
    up = _db_cli(url, "upgrade")
    assert up.returncode == 0, up.stderr
    assert json.loads(up.stdout.strip().splitlines()[-1])["status"] == "current"
    seed = _db_cli(url, "seed")
    assert seed.returncode == 0 and "orders: read=1000 applied=1000" in seed.stdout

    backup = tmp_path / "backup.db"
    assert _db_cli(url, "backup", str(backup)).returncode == 0

    engine = build_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM orders"))
    engine.dispose()

    refused = _db_cli(url, "restore", str(backup))
    assert refused.returncode != 0 and "--yes" in refused.stderr
    assert _db_cli(url, "restore", str(backup), "--yes").returncode == 0

    engine = build_engine(url)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM orders")) == 1000
        assert conn.scalar(text("SELECT count(*) FROM orders WHERE shipped_at IS NOT NULL")) > 900
    engine.dispose()

    down = _db_cli(url, "downgrade", "0001")
    assert down.returncode != 0  # needs --yes


def test_upgrade_cli_backs_up_an_existing_file_first(tmp_path: Path) -> None:
    db = tmp_path / "existing.db"
    url = f"sqlite:///{db}"
    engine = build_engine(url)
    migrations.upgrade(engine, "0001")
    engine.dispose()
    result = _db_cli(url, "upgrade")
    assert result.returncode == 0, result.stderr
    assert "backup written to" in result.stdout
    assert list(tmp_path.glob("existing.backup-*.db"))


def test_restore_rejects_a_corrupt_backup(tmp_path: Path) -> None:
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database")
    with pytest.raises(Exception):  # noqa: B017 - sqlite raises DatabaseError subclasses
        migrations.restore_sqlite(bad, f"sqlite:///{tmp_path / 'target.db'}")


def test_seed_refuses_production(tmp_path: Path) -> None:
    env_url = f"sqlite:///{tmp_path / 'prod.db'}"
    result = subprocess.run(
        [sys.executable, "scripts/db.py", "seed"], cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_URL": env_url, "APP_ENV": "production"},
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert result.returncode != 0 and "production" in result.stderr


def test_seeded_demo_matches_snapshot_rule_counts() -> None:
    engine = build_engine("sqlite://")
    migrations.upgrade(engine)
    factory = build_session_factory(engine)
    results = seed_from_csv(factory, DATA)
    assert set(results) == {"orders", "tickets", "shipment_events"}
    with factory() as s:
        late_dispatch = s.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.status == "shipped", Order.shipped_at >= datetime(2026, 11, 20, 18, 0))
            .where(Order.created_at < datetime(2026, 11, 20, 18, 0))
        )
    assert late_dispatch and late_dispatch > 0  # old orders dispatched recently exist
