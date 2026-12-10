from fastapi.testclient import TestClient


def test_dashboard_metrics_match_fixture(client: TestClient) -> None:
    s = client.get("/api/dashboard/stats").json()
    assert s["total_orders"] == 11
    assert s["orders_shipped"] == 5
    assert s["orders_delivered"] == 3
    assert s["orders_packed"] == 1
    assert s["orders_returned"] == 1
    assert s["delayed_shipments"] == 2
    assert s["shipped_missing_tracking"] == 2
    assert s["orders_requiring_attention"] == 4
    assert s["open_tickets"] == 9
    assert s["customers_with_multiple_open_tickets"] == 1


def test_analytics(client: TestClient) -> None:
    a = client.get("/api/dashboard/analytics").json()
    assert sum(x["count"] for x in a["status_breakdown"]) == 11
    assert {"label": "Not assigned", "count": 2} in a["courier_breakdown"]
    assert sum(x["count"] for x in a["ticket_channels"]) == 12
    # non-returned orders: DB10231 + DB20001..DB20007 at ₹540, plus DB10232 and DB10233
    assert a["revenue_excluding_returns"] == 540 * 8 + 798 + 747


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


def test_ticket_includes_customer_and_latest_order(client: TestClient) -> None:
    t = client.get("/api/tickets/t501").json()
    assert t["customer_name"] == "Asha R"
    assert t["latest_order"]["order_id"] == "DB10233"
    assert t["channel"] == "whatsapp"


def test_unknown_ticket_404(client: TestClient) -> None:
    resp = client.get("/api/tickets/T000")
    assert resp.status_code == 404
    assert resp.json()["error"]["message"] == "Ticket T000 not found"


def test_pagination(client: TestClient) -> None:
    p1 = client.get("/api/tickets?page=1&page_size=4").json()
    p2 = client.get("/api/tickets?page=2&page_size=4").json()
    p3 = client.get("/api/tickets?page=3&page_size=4").json()
    assert (p1["total"], p1["pages"], p1["page"]) == (9, 3, 1)
    assert len(p1["items"]) == 4 and len(p2["items"]) == 4 and len(p3["items"]) == 1
    ids = [t["ticket_id"] for p in (p1, p2, p3) for t in p["items"]]
    assert len(set(ids)) == 9
    beyond = client.get("/api/tickets?page=10&page_size=4").json()
    assert beyond["items"] == [] and beyond["total"] == 9


def test_pagination_limits_enforced(client: TestClient) -> None:
    assert client.get("/api/tickets?page_size=101").status_code == 422
    assert client.get("/api/orders/flags/delayed?page_size=0").status_code == 422


def test_invalid_path_params(client: TestClient) -> None:
    assert client.get("/api/tickets/T5%2001").status_code in (404, 422)
    assert client.get("/api/orders/DB-1").status_code == 422
