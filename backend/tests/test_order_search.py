import pytest
from fastapi.testclient import TestClient

from app.core.errors import InvalidInputError
from app.schemas.orders import SearchType
from app.services.orders.search import parse_search_query


def search(client: TestClient, q: str, type: str | None = None):
    params = {"q": q} | ({"type": type} if type else {})
    return client.get("/api/orders/search", params=params)


def test_search_by_phone_returns_all_customer_orders(client: TestClient) -> None:
    body = search(client, "9876500011").json()
    assert body["found"] is True
    assert body["search_type"] == "phone"
    assert [o["order_id"] for o in body["orders"]] == ["DB10233", "DB10231"]
    assert body["customer"]["name"] == "Asha R"
    assert body["customer"]["total_orders"] == 2
    # Phone search identifies a customer, not one order.
    assert body["matched_order_id"] is None
    assert body["latest_order_id"] == "DB10233"


def test_search_by_order_id_returns_whole_customer_history(client: TestClient) -> None:
    body = search(client, "DB10231").json()
    assert body["search_type"] == "order_id"
    # The matched order is not the latest: the UI labels them separately.
    assert body["matched_order_id"] == "DB10231"
    assert body["latest_order_id"] == "DB10233"
    assert [o["order_id"] for o in body["orders"]] == ["DB10233", "DB10231"]


def test_search_by_awb_returns_whole_customer_history(client: TestClient) -> None:
    body = search(client, "DL883201").json()
    assert body["search_type"] == "awb"
    assert body["matched_order_id"] == "DB10231"
    assert body["latest_order_id"] == "DB10233"
    assert len(body["orders"]) == 2
    assert body["ambiguous"] is False


def test_awb_shared_by_two_customers_asks_which_order(client: TestClient) -> None:
    body = search(client, "EE424242").json()
    assert body["found"] is False and body["ambiguous"] is True
    assert body["orders"] == []
    assert [c["order_id"] for c in body["candidates"]] == ["DB20013", "DB20012"]
    assert {c["phone_last4"] for c in body["candidates"]} == {"2121", "3131"}
    assert "Choose the order" in body["message"]
    # Picking a candidate is an order-ID search.
    picked = search(client, "DB20012").json()
    assert picked["customer"]["name"] == "Shared One"


def test_history_ties_break_on_order_id_descending(client: TestClient) -> None:
    body = search(client, "9888888888").json()
    assert [o["order_id"] for o in body["orders"]] == ["DB20011", "DB20010", "DB20009"]
    assert body["latest_order_id"] == "DB20011"


def test_api_datetimes_carry_the_india_offset(client: TestClient) -> None:
    order = search(client, "DB10231").json()["orders"][1]
    assert order["created_at"] == "2026-11-20T10:12:00+05:30"
    assert order["shipped_at"] is None and order["delay_state"] == "dispatch_unknown"


def test_results_are_newest_first(client: TestClient) -> None:
    orders = search(client, "9111111111").json()["orders"]
    dates = [o["created_at"] for o in orders]
    assert dates == sorted(dates, reverse=True)


@pytest.mark.parametrize("q", ["db10231", "  DB10231  ", "Db10231"])
def test_order_id_is_case_and_whitespace_insensitive(client: TestClient, q: str) -> None:
    assert search(client, q).json()["matched_order_id"] == "DB10231"


@pytest.mark.parametrize("q", ["dl883201", " DL883201 "])
def test_awb_is_case_and_whitespace_insensitive(client: TestClient, q: str) -> None:
    assert search(client, q).json()["matched_order_id"] == "DB10231"


@pytest.mark.parametrize("q", ["+91 98765 00011", "098765-00011", "919876500011", " 9876500011 "])
def test_phone_formats_are_normalised(client: TestClient, q: str) -> None:
    body = search(client, q).json()
    assert body["query"] == "9876500011"
    assert len(body["orders"]) == 2


def test_explicit_search_type(client: TestClient) -> None:
    assert search(client, "BD772110", "awb").json()["customer"]["name"] == "Rohit K"
    assert search(client, "9876500022", "phone").json()["found"] is True


def test_explicit_type_mismatch_is_rejected(client: TestClient) -> None:
    resp = search(client, "DL883201", "phone")
    assert resp.status_code == 422
    assert "mobile number" in resp.json()["error"]["message"]


@pytest.mark.parametrize("q", ["9000000000", "DB99999", "ZZ123456"])
def test_no_results_returns_empty_state(client: TestClient, q: str) -> None:
    resp = search(client, q)
    assert resp.status_code == 200
    body = resp.json()
    assert body["found"] is False
    assert body["orders"] == []
    assert body["customer"] is None
    assert "No orders found" in body["message"]


@pytest.mark.parametrize("q", ["", "   ", "ab", "x" * 41, "hello world!", "<script>"])
def test_invalid_input_rejected(client: TestClient, q: str) -> None:
    resp = search(client, q)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] in ("invalid_input", "validation_error")


@pytest.mark.parametrize(
    "q", ["' OR '1'='1", "9876500011' OR 1=1--", "DB10231; DROP TABLE orders", "1 OR 1=1"]
)
def test_sql_injection_attempts_are_harmless(client: TestClient, q: str) -> None:
    resp = search(client, q)
    assert resp.status_code in (200, 422)
    if resp.status_code == 200:
        assert resp.json()["found"] is False
    # Table still intact and unchanged.
    assert client.get("/api/dashboard/stats").json()["total_orders"] == 17


def test_search_requires_q(client: TestClient) -> None:
    assert client.get("/api/orders/search").status_code == 422


def test_invalid_type_rejected(client: TestClient) -> None:
    assert search(client, "9876500011", "email").status_code == 422


def test_get_order_and_history(client: TestClient) -> None:
    assert client.get("/api/orders/db10232").json()["customer_name"] == "Rohit K"
    history = client.get("/api/orders/DB10231/history").json()
    assert [o["order_id"] for o in history["orders"]] == ["DB10233", "DB10231"]
    assert history["customer"]["has_multiple_open_tickets"] is False


def test_get_unknown_order_is_404(client: TestClient) -> None:
    resp = client.get("/api/orders/DB00000")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
    assert client.get("/api/orders/DB00000/history").status_code == 404


def test_search_response_includes_customer_ticket_flag(client: TestClient) -> None:
    customer = search(client, "9111111111").json()["customer"]
    assert customer["open_tickets"] == 2
    assert customer["has_multiple_open_tickets"] is True


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("DB10231", (SearchType.ORDER_ID, "DB10231")),
        ("9876500011", (SearchType.PHONE, "9876500011")),
        ("dl883201", (SearchType.AWB, "DL883201")),
    ],
)
def test_parse_search_query_auto_detects(raw: str, expected: tuple) -> None:
    parsed = parse_search_query(raw)
    assert (parsed.search_type, parsed.value) == expected


def test_parse_rejects_short_numbers_as_phone() -> None:
    with pytest.raises(InvalidInputError):
        parse_search_query("12345", SearchType.PHONE)


@pytest.mark.parametrize(
    "path",
    [
        "/api/orders/search?q=DB10231&limit=1",
        "/api/orders/search?q=DL883201&limit=1",
        "/api/orders/DB10231/history?limit=1",
    ],
)
def test_history_pages_preserve_totals_and_order(client, path) -> None:
    first = client.get(path).json()
    assert [o["order_id"] for o in first["orders"]] == ["DB10233"]
    assert first["next_cursor"] and first["customer"]["total_orders"] == 2
    second = client.get(path + "&cursor=" + first["next_cursor"]).json()
    assert second["customer"] == first["customer"]
    assert [o["order_id"] for o in second["orders"]] == ["DB10231"]
    assert second["next_cursor"] is None
    if "/search" in path:
        assert first["matched_order"]["order_id"] == "DB10231"
        assert second["matched_order"] is None
        assert first["latest_order_id"] == second["latest_order_id"] == "DB10233"


def test_history_cursor_handles_ties_and_newer_inserts(client) -> None:
    from tests.conftest import NOW, order

    factory = client.app.state.session_factory
    with factory.begin() as session:
        for i in range(3):
            session.add(order(f"DB7000{i}", "9123456789", "Same Time", NOW, "packed"))
    path = "/api/orders/search?q=9123456789&limit=2"
    first = client.get(path).json()
    assert [o["order_id"] for o in first["orders"]] == ["DB70002", "DB70001"]
    with factory.begin() as session:
        session.add(order("DB70003", "9123456789", "Same Time", NOW, "packed"))
    second = client.get(path + "&cursor=" + first["next_cursor"]).json()
    assert [o["order_id"] for o in second["orders"]] == ["DB70000"]
    assert second["latest_order_id"] == "DB70003"
    assert second["next_cursor"] is None
