from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Order
from app.services.orders.flags import delay_state, is_delayed
from app.services.orders.service import OrderService
from app.utils.clock import fixed_clock
from tests.conftest import NOW, make_settings


def shipped(
    dispatched: datetime | None, status: str = "shipped", created: datetime | None = None
) -> Order:
    created = created or (dispatched or NOW) - timedelta(days=1)
    return Order(order_id="X", status=status, created_at=created, shipped_at=dispatched)


def test_dispatched_exactly_seven_days_ago_is_not_delayed() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=7)), NOW, 7) is False


def test_dispatched_seven_days_and_one_second_ago_is_delayed() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=7, seconds=1)), NOW, 7) is True
    assert is_delayed(shipped(NOW - timedelta(days=30)), NOW, 7) is True


def test_old_order_dispatched_recently_is_not_delayed() -> None:
    order = shipped(NOW - timedelta(days=2), created=NOW - timedelta(days=20))
    assert delay_state(order, NOW, 7) == "in_transit"


def test_unknown_dispatch_is_its_own_state_not_delayed() -> None:
    order = shipped(None, created=NOW - timedelta(days=30))
    assert delay_state(order, NOW, 7) == "dispatch_unknown"
    assert is_delayed(order, NOW, 7) is False


@pytest.mark.parametrize("status", ["delivered", "returned", "packed"])
def test_orders_not_in_transit_are_never_delayed(status: str) -> None:
    assert delay_state(shipped(NOW - timedelta(days=30), status), NOW, 7) == "not_in_transit"


def test_threshold_is_configurable() -> None:
    assert is_delayed(shipped(NOW - timedelta(days=4)), NOW, 3) is True


def test_aware_now_is_compared_in_india_time() -> None:
    # 12:30 UTC is 18:00 IST, i.e. NOW.
    aware_now = datetime(2026, 11, 27, 12, 30, tzinfo=UTC)
    assert is_delayed(shipped(NOW - timedelta(days=7)), aware_now, 7) is False
    assert is_delayed(shipped(NOW - timedelta(days=7, seconds=1)), aware_now, 7) is True


def test_delayed_endpoint_uses_dispatch_date(client: TestClient) -> None:
    body = client.get("/api/orders/flags/delayed").json()
    ids = [o["order_id"] for o in body["items"]]
    assert ids == ["DB20010", "DB20002"]  # oldest dispatch first
    assert body["total"] == 2 and body["next_cursor"] is None
    assert all(o["delay_state"] == "delayed" and o["is_delayed"] for o in body["items"])
    for excluded in ("DB20001", "DB20008", "DB10231", "DB20003"):
        assert excluded not in ids


@pytest.mark.parametrize(
    ("age", "expected"),
    [(timedelta(days=3), False), (timedelta(days=3, seconds=1), True)],
)
def test_estimated_delay_uses_strict_configured_cutoff(session_factory, age, expected) -> None:
    from tests.conftest import order

    with session_factory() as session:
        service = OrderService(session, NOW, threshold_days=3)
        row = order("DB77777", "9876500011", "Test", NOW - age, "shipped")
        result = service.to_out(row)
        assert result.is_delay_estimated is expected
        assert result.delay_state == "dispatch_unknown" and not result.is_delayed
        assert result.shipped_at is None and result.days_since_shipped is None
        row.shipped_at = NOW - timedelta(hours=1)
        assert not service.to_out(row).is_delay_estimated
        row.shipped_at = None
        row.status = "delivered"
        assert not service.to_out(row).is_delay_estimated


def test_dispatch_unknown_endpoint(client: TestClient) -> None:
    body = client.get("/api/orders/flags/dispatch-unknown").json()
    assert [o["order_id"] for o in body["items"]] == ["DB10231", "DB20005"]
    assert [o["is_delay_estimated"] for o in body["items"]] == [True, False]
    assert not any(o["is_delayed"] for o in body["items"])
    assert all(
        o["shipped_at"] is None and o["delay_state"] == "dispatch_unknown" for o in body["items"]
    )


def test_delayed_list_cursor_pages_without_gaps(client: TestClient) -> None:
    first = client.get("/api/orders/flags/delayed?limit=1").json()
    assert [o["order_id"] for o in first["items"]] == ["DB20010"] and first["next_cursor"]
    second = client.get(f"/api/orders/flags/delayed?limit=1&cursor={first['next_cursor']}").json()
    assert [o["order_id"] for o in second["items"]] == ["DB20002"]
    assert second["next_cursor"] is None and second["total"] == 2


@pytest.mark.parametrize("cursor", ["garbage", "W10", "WyIyMDI2Il0"])
def test_bad_cursor_is_a_clear_error(client: TestClient, cursor: str) -> None:
    resp = client.get(f"/api/orders/flags/delayed?cursor={cursor}")
    assert resp.status_code == 422
    assert "cursor" in resp.json()["error"]["message"]


def test_delay_fields_in_search_results(client: TestClient) -> None:
    orders = {
        o["order_id"]: o for o in client.get("/api/orders/search?q=9111111111").json()["orders"]
    }
    assert orders["DB20002"]["is_delayed"] is True
    assert orders["DB20001"]["is_delayed"] is False
    assert orders["DB20001"]["days_since_shipped"] == 7
    assert orders["DB20001"]["shipped_at"].endswith("+05:30")


def _all_pages(c: TestClient, url: str) -> list[dict]:
    items, cursor = [], None
    while True:
        page = c.get(url + (f"&cursor={cursor}" if cursor else "")).json()
        items += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            return items


def test_sql_and_python_delay_rules_agree_on_full_dataset() -> None:
    settings = make_settings(auto_seed=True)
    with TestClient(create_app(settings, clock=fixed_clock(NOW))) as c:
        delayed = _all_pages(c, "/api/orders/flags/delayed?limit=7")
        unknown = _all_pages(c, "/api/orders/flags/dispatch-unknown?limit=3")
        stats = c.get("/api/dashboard/stats").json()
        with c.app.state.session_factory() as s:  # type: ignore[attr-defined]
            orders = list(s.scalars(select(Order)))
    py_delayed = {o.order_id for o in orders if delay_state(o, NOW, 7) == "delayed"}
    py_unknown = {o.order_id for o in orders if delay_state(o, NOW, 7) == "dispatch_unknown"}
    assert {o["order_id"] for o in delayed} == py_delayed
    assert {o["order_id"] for o in unknown} == py_unknown
    assert len(delayed) == len(py_delayed) > 10  # no duplicates across pages
    assert stats["delayed_shipments"] == len(py_delayed)
    assert stats["dispatch_date_unavailable"] == len(py_unknown)
    assert "DB10231" in py_unknown  # original order: no dispatch date was ever given
    # Generated dispatch fixtures respect created <= dispatch <= snapshot.
    assert all(o.created_at <= o.shipped_at <= NOW for o in orders if o.shipped_at)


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
    items = {t["ticket_id"]: t for t in client.get("/api/tickets?limit=100").json()["items"]}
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
