from fastapi.testclient import TestClient
from sqlalchemy import event

from tests.conftest import NOW


def test_dashboard_metrics_match_fixture(client: TestClient) -> None:
    s = client.get("/api/dashboard/stats").json()
    assert s["as_of"] == NOW.isoformat() + "+05:30"
    assert s["total_orders"] == 17
    assert s["orders_shipped"] == 8
    assert s["orders_delivered"] == 5
    assert s["orders_packed"] == 2
    assert s["orders_returned"] == 1
    assert s["delayed_shipments"] == 2
    assert s["dispatch_date_unavailable"] == 2
    assert s["shipped_missing_tracking"] == 2
    # Distinct orders: DB20002, DB20010 (delayed), DB20004 (no AWB), DB20005 (no courier and
    # no dispatch date), DB10231 (no dispatch date).
    assert s["orders_requiring_attention"] == 5
    assert s["open_tickets"] == 9
    assert s["customers_with_multiple_open_tickets"] == 1


def test_dashboard_counts_equal_the_lists_they_link_to(client: TestClient) -> None:
    s = client.get("/api/dashboard/stats").json()
    assert s["delayed_shipments"] == client.get("/api/orders/flags/delayed").json()["total"]
    assert (
        s["dispatch_date_unavailable"]
        == client.get("/api/orders/flags/dispatch-unknown").json()["total"]
    )
    missing = client.get("/api/orders/flags/missing-tracking").json()
    assert s["shipped_missing_tracking"] == missing["total"]
    assert [o["order_id"] for o in missing["items"]] == ["DB20004", "DB20005"]
    assert s["open_tickets"] == client.get("/api/tickets").json()["total"]
    assert (
        s["customers_with_multiple_open_tickets"]
        == client.get("/api/tickets/flags/multiple-open").json()["total"]
    )


def test_analytics(client: TestClient) -> None:
    a = client.get("/api/dashboard/analytics").json()
    assert sum(x["count"] for x in a["status_breakdown"]) == 17
    assert {"label": "Not assigned", "count": 2} in a["courier_breakdown"]
    assert sum(x["count"] for x in a["ticket_channels"]) == 12
    # 16 non-returned orders: 14 at ₹540, plus DB10232 (₹798) and DB10233 (₹747).
    assert a["revenue_excluding_returns"] == 540 * 14 + 798 + 747


def test_ticket_list_defaults_to_open_newest_first(client: TestClient) -> None:
    body = client.get("/api/tickets").json()
    assert body["total"] == 9
    assert all(t["status"] == "open" for t in body["items"])
    dates = [t["created_at"] for t in body["items"]]
    assert dates == sorted(dates, reverse=True)


def test_ticket_list_status_filter(client: TestClient) -> None:
    assert client.get("/api/tickets?status=closed").json()["total"] == 3
    assert client.get("/api/tickets?status=all").json()["total"] == 12
    assert client.get("/api/tickets?status=bogus").status_code == 422


def test_ticket_list_phone_filter_normalises(client: TestClient) -> None:
    body = client.get("/api/tickets", params={"phone": "+91 91111 11111", "status": "all"}).json()
    assert body["total"] == 3


def test_ticket_includes_customer_latest_order_channel_and_message(client: TestClient) -> None:
    t = client.get("/api/tickets/t501").json()
    assert t["customer_name"] == "Asha R"
    assert t["latest_order"]["order_id"] == "DB10233"
    assert t["channel"] == "whatsapp" and t["message"] == "where is my order??"
    assert t["open_ticket_count"] == 1


def test_unknown_ticket_404(client: TestClient) -> None:
    resp = client.get("/api/tickets/T000")
    assert resp.status_code == 404
    assert resp.json()["error"]["message"] == "Ticket T000 not found"


def test_cursor_pagination_walks_every_ticket_once(client: TestClient) -> None:
    seen, cursor, pages = [], None, 0
    while True:
        url = "/api/tickets?limit=4" + (f"&cursor={cursor}" if cursor else "")
        page = client.get(url).json()
        assert page["total"] == 9 and page["limit"] == 4
        seen += [t["ticket_id"] for t in page["items"]]
        cursor, pages = page["next_cursor"], pages + 1
        if not cursor:
            break
    assert pages == 3 and len(seen) == len(set(seen)) == 9


def test_cursor_tie_break_on_identical_timestamps(client: TestClient) -> None:
    # T601, T604, T606-T609 share created_at = NOW: ticket_id DESC keeps the order stable.
    ids = [t["ticket_id"] for t in client.get("/api/tickets?limit=100").json()["items"]]
    same_time = [i for i in ids if i in {"T601", "T604", "T606", "T607", "T608", "T609"}]
    assert same_time == sorted(same_time, reverse=True)
    first = client.get("/api/tickets?limit=2").json()
    second = client.get(f"/api/tickets?limit=2&cursor={first['next_cursor']}").json()
    assert [t["ticket_id"] for t in first["items"] + second["items"]] == ids[:4]


def test_pagination_limits_enforced(client: TestClient) -> None:
    assert client.get("/api/tickets?limit=101").status_code == 422
    assert client.get("/api/orders/flags/delayed?limit=0").status_code == 422
    assert client.get("/api/tickets/flags/multiple-open?page_size=101").status_code == 422


def test_ticket_list_query_count_does_not_grow_with_page_size(client: TestClient) -> None:
    engine = client.app.state.engine  # type: ignore[attr-defined]
    statements: list[str] = []

    def count(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine, "before_cursor_execute", count)
    try:
        client.get("/api/tickets?limit=2&status=all")
        small = len(statements)
        statements.clear()
        client.get("/api/tickets?limit=100&status=all")
        large = len(statements)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert small == large <= 4


def test_suggested_reply_resolves_the_latest_order_once(client: TestClient) -> None:
    engine = client.app.state.engine  # type: ignore[attr-defined]
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get("/api/tickets/T501/suggested-reply").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    latest_lookups = [s for s in statements if "row_number()" in s.lower()]
    assert len(latest_lookups) == 1


def test_invalid_path_params(client: TestClient) -> None:
    assert client.get("/api/tickets/T5%2001").status_code in (404, 422)
    assert client.get("/api/orders/DB-1").status_code == 422
