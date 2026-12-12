"""Run explicitly against a disposable PostgreSQL database. Isolated schema per test."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.shared import SharedLimiter, purge_expired
from app.db import migrations
from app.db.init_db import seed_from_csv
from app.db.session import build_engine, build_session_factory
from app.main import create_app
from app.services.ai.budget import SpendGuard
from tests.conftest import NOW, make_settings


@pytest.fixture
def pg():
    url = make_url(os.environ["TEST_POSTGRES_URL"])
    assert url.get_backend_name() == "postgresql" and url.database == "brew_test"
    root = build_engine(url.render_as_string(hide_password=False))
    schema = "test_" + uuid4().hex
    with root.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    scoped = url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
        hide_password=False
    )
    engine = build_engine(scoped)
    try:
        migrations.upgrade(engine)
        yield scoped, engine
    finally:
        engine.dispose()
        with root.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        root.dispose()


def test_shared_budget_limit_and_migrations(pg):
    _, engine = pg
    guard = SpendGuard(1, engine)
    with ThreadPoolExecutor(max_workers=6) as pool:
        holds = [h for h in pool.map(lambda _: guard.reserve(0.6), range(6)) if h]
    assert len(holds) == 1
    guard.settle(holds[0], 0.2)
    guard.settle(holds[0], 0)
    assert guard.spent_today_inr == 0.2
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda _: SharedLimiter(engine, 2).allow("fixture"), range(6)))
    assert sum(results) == 2
    migrations.downgrade(engine, "0003")
    migrations.upgrade(engine)
    assert guard.spent_today_inr == 0.2


def test_two_workers_share_runtime_and_serve_support(pg):
    url, engine = pg
    settings = make_settings(
        database_url=url, auto_migrate=False, as_of_date=NOW, chat_rate_limit_per_minute=2
    )
    factory = build_session_factory(engine)
    seed_from_csv(factory, settings.data_dir)
    assert seed_from_csv(factory, settings.data_dir)["orders"].rows_inserted == 0
    with TestClient(create_app(settings)) as a, TestClient(create_app(settings)) as b:
        assert a.get("/api/health/ready").status_code == 200
        assert a.get("/api/dashboard/stats").json()["total_orders"] == 1000
        assert a.get("/api/dashboard/analytics").json()["daily_orders"]
        assert a.get("/api/tickets/flags/multiple-open").json()["total"] == 19
        assert (
            a.get("/api/tickets/T501/suggested-reply").json()["latest_order"]["order_id"]
            == "DB10233"
        )
        search = b.get("/api/orders/search?q=DB10231&limit=1").json()
        assert search["matched_order"]["is_delay_estimated"] and search["next_cursor"]
        question = {"message": "How do I make cold brew at home?"}
        assert not a.post("/api/brew-buddy/chat", json=question).json()["cached"]
        assert b.post("/api/brew-buddy/chat", json=question).json()["cached"]
        assert a.post("/api/brew-buddy/chat", json=question).status_code == 429
        metrics = b.get("/api/metrics").json()
        assert metrics["requests"]["routes"]["/api/brew-buddy/chat"]["count"] == 3
        assert metrics["brew_buddy"]["cache_hits"] == 1
        assert metrics["brew_buddy"]["cache"]["size"] == 1
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE runtime_entries SET expires='2000-01-01' WHERE expires IS NOT NULL")
        )
    purge_expired(engine)
    with TestClient(create_app(settings)) as c:
        assert not c.post("/api/brew-buddy/chat", json=question).json()["cached"]
        assert c.get("/api/metrics").json()["brew_buddy"]["provider_successes"] == 2
