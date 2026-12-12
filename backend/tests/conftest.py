from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import REPO_ROOT, Settings
from app.db.init_db import create_schema
from app.db.session import build_engine, build_session_factory
from app.main import create_app
from app.models import Order, Ticket
from app.services.ai.assistant import AssistantAnswer, BrewBuddy
from app.services.ai.cache import LRUCache
from app.services.ai.factory import build_retriever
from app.services.ai.pricing import load_pricing
from app.services.ai.providers import LLMProvider, MockProvider
from app.utils.clock import fixed_clock

NOW = datetime(2026, 11, 27, 18, 0)


def make_settings(**overrides) -> Settings:
    base = {
        "_env_file": None,
        "app_env": "test",
        "database_url": "sqlite://",
        "auto_seed": False,
        "llm_provider": "mock",
        "llm_model": "gemini-2.5-flash-lite",
        "kb_dir": REPO_ROOT / "kb",
        "data_dir": REPO_ROOT / "data",
        "eval_dir": REPO_ROOT / "eval",
        "pricing_file": REPO_ROOT / "config" / "model_pricing.json",
        "log_level": "WARNING",
    }
    base.update(overrides)
    return Settings(**base)


def order(order_id: str, phone: str, name: str, created: datetime, status: str,
          courier: str | None = None, awb: str | None = None, total: int = 540,
          shipped: datetime | None = None) -> Order:  # fmt: skip
    return Order(
        order_id=order_id, customer_phone=phone, customer_name=name, created_at=created,
        status=status, courier=courier, awb=awb, pincode="560034",
        items="Cold Brew 6-pack x1", total=total, shipped_at=shipped,
    )  # fmt: skip


def ticket(ticket_id: str, phone: str, status: str, created: datetime = NOW) -> Ticket:
    return Ticket(
        ticket_id=ticket_id, customer_phone=phone, created_at=created,
        channel="whatsapp", message="where is my order??", status=status,
    )  # fmt: skip


def seed_fixture_data(factory: sessionmaker[Session]) -> None:
    d = datetime.fromisoformat
    with factory.begin() as s:
        s.add_all([
            # The assignment's original sample orders (no dispatch dates were given).
            order("DB10231", "9876500011", "Asha R", d("2026-11-20T10:12:00"), "shipped", "Delhivery", "DL883201"),
            order("DB10232", "9876500022", "Rohit K", d("2026-11-21T14:40:00"), "delivered", "BlueDart", "BD772110", 798),
            order("DB10233", "9876500011", "Asha R", d("2026-11-25T09:05:00"), "packed", None, None, 747),
            order("DB10234", "9876500033", "Meera S", d("2026-11-18T18:22:00"), "returned", "Delhivery", "DL883355"),
            # Delay boundary: dispatched exactly 7 days ago / 7 days and 1 second ago.
            order("DB20001", "9111111111", "Exact Seven", NOW - timedelta(days=8), "shipped", "BlueDart", "BD000001", shipped=NOW - timedelta(days=7)),
            order("DB20002", "9111111111", "Exact Seven", NOW - timedelta(days=9), "shipped", "BlueDart", "BD000002", shipped=NOW - timedelta(days=7, seconds=1)),
            order("DB20003", "9222222222", "Old Delivered", NOW - timedelta(days=20), "delivered", "Delhivery", "DL000003", shipped=NOW - timedelta(days=19)),
            order("DB20004", "9333333333", "No Awb", NOW - timedelta(days=1), "shipped", "BlueDart", None, shipped=NOW - timedelta(hours=20)),
            order("DB20005", "9444444444", "No Courier", NOW - timedelta(days=1), "shipped", None, None),
            order("DB20006", "9555555555", "Odd Status", NOW - timedelta(days=2), "on_hold", None, None),
            order("DB20007", "9666666666", "No Tickets", NOW - timedelta(days=3), "delivered", "BlueDart", "BD000007", shipped=NOW - timedelta(days=2)),
            # Old order, dispatched only two days ago: NOT delayed.
            order("DB20008", "9777777777", "Late Dispatch", NOW - timedelta(days=20), "shipped", "XpressBees", "XB000008", shipped=NOW - timedelta(days=2)),
            # Same created_at for two orders: newest-first ties break on order_id DESC.
            order("DB20009", "9888888888", "Tie Break", NOW - timedelta(days=30), "delivered", "BlueDart", "BD000009", shipped=NOW - timedelta(days=29)),
            order("DB20010", "9888888888", "Tie Break", NOW - timedelta(days=15), "shipped", "BlueDart", "BD000010", shipped=NOW - timedelta(days=12)),
            order("DB20011", "9888888888", "Tie Break", NOW - timedelta(days=15), "packed", None, None),
            # One AWB on two different customers' orders.
            order("DB20012", "9121212121", "Shared One", NOW - timedelta(days=10), "delivered", "Ecom Express", "EE424242", shipped=NOW - timedelta(days=9)),
            order("DB20013", "9131313131", "Shared Two", NOW - timedelta(days=3), "shipped", "Ecom Express", "EE424242", shipped=NOW - timedelta(days=2)),
        ])  # fmt: skip
        s.add_all([
            ticket("T501", "9876500011", "open", d("2026-11-26T11:00:00")),
            ticket("T502", "9876500033", "open", d("2026-11-26T12:30:00")),
            ticket("T601", "9111111111", "open"),
            ticket("T602", "9111111111", "open", NOW - timedelta(hours=1)),
            ticket("T603", "9111111111", "closed"),
            ticket("T604", "9222222222", "open"),
            ticket("T605", "9222222222", "closed"),
            ticket("T606", "9999999999", "open"),
            ticket("T607", "9333333333", "open"),
            ticket("T608", "9444444444", "open"),
            ticket("T609", "9555555555", "open"),
            ticket("T610", "9876500022", "closed"),
        ])  # fmt: skip


def build_test_assistant(settings: Settings, provider: LLMProvider | None = None,
                         cache: bool = False) -> BrewBuddy:  # fmt: skip
    return BrewBuddy(
        retriever=build_retriever(settings),
        provider=provider or MockProvider(settings.llm_model),
        pricing=load_pricing(settings.pricing_file),
        cache=LRUCache[AssistantAnswer](16) if cache else None,
    )


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = build_engine("sqlite://")
    create_schema(engine)
    factory = build_session_factory(engine)
    seed_fixture_data(factory)
    yield factory
    engine.dispose()


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings, clock=fixed_clock(NOW), assistant=build_test_assistant(settings))
    with TestClient(app) as c:
        seed_fixture_data(app.state.session_factory)
        yield c


@pytest.fixture
def assistant(settings: Settings) -> BrewBuddy:
    return build_test_assistant(settings)
