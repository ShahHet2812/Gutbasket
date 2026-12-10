from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Order
from app.services.orders.flags import is_delayed
from app.utils.clock import fixed_clock
from tests.conftest import NOW, make_settings


def shipped(created: datetime, status: str = "shipped") -> Order:
    return Order(order_id="X", status=status, created_at=created)


def test_exactly_seven_days_is_not_delayed() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=7)), NOW, 7) is False


def test_more_than_seven_days_is_delayed() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=7, seconds=1)), NOW, 7) is True
    assert is_delayed(shipped(NOW - timedelta(days=30)), NOW, 7) is True


def test_recent_shipment_not_delayed() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=2)), NOW, 7) is False


def test_delivered_returned_packed_never_delayed() -> None:
    old = NOW - timedelta(days=30)
    for status in ("delivered", "returned", "packed"):
        assert is_delayed(shipped(old, status), NOW, 7) is False


def test_threshold_is_configurable() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=4)), NOW, 3) is True


def test_delayed_endpoint(client: TestClient) -> None:
    body = client.get("/api/orders/flags/delayed").json()
    ids = [o["order_id"] for o in body["items"]]
    # DB10231 (2026-11-20 10:12, shipped) and DB20002 (7d 1min) are delayed.
    assert ids == ["DB10231", "DB20002"]
    assert body["total"] == 2
    assert all(o["is_delayed"] for o in body["items"])
    assert "DB20001" not in ids  # exactly 7 days
    assert "DB20003" not in ids  # delivered


def test_delay_flag_shown_in_search_results(client: TestClient) -> None:
    orders = {
        o["order_id"]: o for o in client.get("/api/orders/search?q=9111111111").json()["orders"]
    }
    assert orders["DB20002"]["is_delayed"] is True
    assert orders["DB20001"]["is_delayed"] is False


def test_sql_and_python_delay_rules_agree_on_full_dataset() -> None:
    settings = make_settings(auto_seed=True)
    with TestClient(create_app(settings, clock=fixed_clock(NOW))) as c:
        sql_ids = {
            o["order_id"]
            for page in (1, 2, 3)
            for o in c.get(f"/api/orders/flags/delayed?page={page}&page_size=100").json()["items"]
        }
        with c.app.state.session_factory() as s:  # type: ignore[attr-defined]
            py_ids = {o.order_id for o in s.scalars(select(Order)) if is_delayed(o, NOW, 7)}
    assert sql_ids == py_ids
    assert len(sql_ids) > 10


def test_multiple_open_tickets_flag(client: TestClient) -> None:
    body = client.get("/api/tickets/flags/multiple-open").json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["customer_phone"] == "9111111111"
    assert item["open_ticket_count"] == 2  # closed T603 not counted
    assert item["ticket_ids"] == ["T601", "T602"]
    assert item["customer_name"] == "Exact Seven"


def test_exactly_one_open_ticket_not_flagged(client: TestClient) -> None:
    flagged = [
        i["customer_phone"] for i in client.get("/api/tickets/flags/multiple-open").json()["items"]
    ]
    assert "9222222222" not in flagged  # one open + one closed
    assert "9876500011" not in flagged


def test_ticket_list_carries_customer_flag(client: TestClient) -> None:
    items = {t["ticket_id"]: t for t in client.get("/api/tickets?page_size=100").json()["items"]}
    assert items["T601"]["has_multiple_open_tickets"] is True
    assert items["T604"]["has_multiple_open_tickets"] is False
    assert items["T604"]["open_ticket_count"] == 1


def test_customer_with_no_tickets(client: TestClient) -> None:
    customer = client.get("/api/orders/search?q=9666666666").json()["customer"]
    assert customer["open_tickets"] == 0
    assert customer["has_multiple_open_tickets"] is False
    flagged = client.get("/api/tickets/flags/multiple-open").json()["items"]
    assert all(i["customer_phone"] != "9666666666" for i in flagged)


def test_customer_with_only_closed_tickets(client: TestClient) -> None:
    rohit = client.get("/api/orders/search?q=9876500022").json()["customer"]
    assert rohit["open_tickets"] == 0
    assert rohit["has_multiple_open_tickets"] is False
