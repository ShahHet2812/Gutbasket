from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.models import Order
from app.schemas.tickets import ReplyType
from app.services.tickets import replies
from app.services.tickets.replies import build_reply


def make(status: str, courier: str | None = "Delhivery", awb: str | None = "DL1") -> Order:
    return Order(
        order_id="DB1", customer_phone="9876500011", customer_name="Asha R",
        created_at=datetime(2026, 11, 20), status=status, courier=courier, awb=awb,
        pincode="560034", items="x", total=1,
    )  # fmt: skip


def test_packed_reply() -> None:
    r = build_reply(make("packed", None, None), "Asha R")
    assert r.reply_type is ReplyType.PACKED
    assert replies.PACKED in r.text
    assert r.text.startswith("Hi Asha,")


def test_shipped_reply_includes_courier_and_awb() -> None:
    r = build_reply(make("shipped", "BlueDart", "BD772110"), "Asha R")
    assert r.reply_type is ReplyType.SHIPPED
    assert "Your order has been shipped via BlueDart. Your tracking number is BD772110." in r.text
    assert r.warnings == []


def test_delivered_reply() -> None:
    r = build_reply(make("delivered"), "Asha R")
    assert r.reply_type is ReplyType.DELIVERED
    assert replies.DELIVERED in r.text


def test_returned_reply() -> None:
    r = build_reply(make("returned"), "Asha R")
    assert r.reply_type is ReplyType.RETURNED
    assert replies.RETURNED in r.text


def test_shipped_missing_awb() -> None:
    r = build_reply(make("shipped", "BlueDart", None), "Asha R")
    assert r.reply_type is ReplyType.SHIPPED_MISSING_TRACKING
    assert "BlueDart" in r.text
    assert "None" not in r.text
    assert any("AWB" in w for w in r.warnings)


def test_shipped_missing_courier() -> None:
    r = build_reply(make("shipped", None, None), "Asha R")
    assert r.reply_type is ReplyType.SHIPPED_MISSING_TRACKING
    assert "None" not in r.text
    assert any("Courier" in w for w in r.warnings)


def test_no_order() -> None:
    r = build_reply(None, None)
    assert r.reply_type is ReplyType.NO_ORDER
    assert r.text.startswith("Hi there,")
    assert r.warnings


def test_unknown_status() -> None:
    r = build_reply(make("on_hold"), "Asha R")
    assert r.reply_type is ReplyType.UNKNOWN_STATUS
    assert any("on_hold" in w for w in r.warnings)


def test_reply_never_claims_message_was_sent() -> None:
    for status in ("packed", "shipped", "delivered", "returned"):
        assert "has been sent" not in build_reply(make(status), "A").text.lower()


@pytest.mark.parametrize(
    ("ticket_id", "reply_type", "order_id"),
    [
        ("T501", "packed", "DB10233"),  # Asha's latest order is packed
        ("T502", "returned", "DB10234"),
        ("T604", "delivered", "DB20003"),
        ("T601", "shipped", "DB20001"),
        ("T607", "shipped_missing_tracking", "DB20004"),
        ("T608", "shipped_missing_tracking", "DB20005"),
        ("T609", "unknown_status", "DB20006"),
    ],
)
def test_suggested_reply_api_uses_latest_order(
    client: TestClient, ticket_id: str, reply_type: str, order_id: str
) -> None:
    body = client.get(f"/api/tickets/{ticket_id}/suggested-reply").json()
    assert body["reply_type"] == reply_type
    assert body["latest_order"]["order_id"] == order_id
    assert order_id in body["reply"]


def test_delay_states_add_agent_warnings_not_customer_text() -> None:
    delayed = build_reply(make("shipped", "BlueDart", "BD1"), "Asha R", "delayed")
    unknown = build_reply(make("shipped", "BlueDart", "BD1"), "Asha R", "dispatch_unknown")
    on_time = build_reply(make("shipped", "BlueDart", "BD1"), "Asha R", "in_transit")
    assert any("more than 7 days" in w for w in delayed.warnings)
    assert any("No dispatch date" in w for w in unknown.warnings)
    assert on_time.warnings == []
    assert delayed.text == on_time.text  # the customer draft does not change


def test_suggested_reply_warns_when_dispatch_date_is_missing(client: TestClient) -> None:
    body = client.get("/api/tickets/T608/suggested-reply").json()  # DB20005: no dispatch date
    assert any("No dispatch date" in w for w in body["warnings"])
    assert body["latest_order"]["delay_state"] == "dispatch_unknown"


def test_suggested_reply_for_customer_without_orders(client: TestClient) -> None:
    body = client.get("/api/tickets/T606/suggested-reply").json()
    assert body["reply_type"] == "no_order"
    assert body["latest_order"] is None
    assert body["customer_name"] is None


def test_suggested_reply_unknown_ticket_404(client: TestClient) -> None:
    assert client.get("/api/tickets/T999/suggested-reply").status_code == 404
