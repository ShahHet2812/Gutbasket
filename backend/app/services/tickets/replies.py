"""Suggested-reply templates for "where is my order?" tickets.

Pure functions: given the customer's latest order, return the reply type, the text and
any warnings the agent should see before sending.
"""

from dataclasses import dataclass, field

from app.models import Order
from app.schemas.tickets import ReplyType

PACKED = (
    "Your order has been packed and is getting ready for dispatch. "
    "We will share tracking information once it ships."
)
SHIPPED = (
    "Your order has been shipped via {courier}. Your tracking number is {awb}. "
    "Please use this information to follow your delivery."
)
SHIPPED_NO_AWB = (
    "Your order has been shipped via {courier}. Your tracking number is being generated "
    "and we will share it with you shortly."
)
SHIPPED_NO_COURIER = (
    "Your order has been shipped. We are confirming the courier and tracking details "
    "and will share them with you shortly."
)
DELIVERED = (
    "According to our records, your order has been marked as delivered. If you have not "
    "received it, please let us know so our support team can investigate."
)
RETURNED = (
    "Your order has been marked as returned. Our support team can help you with the next "
    "steps regarding your order."
)
NO_ORDER = (
    "We could not find an order linked to this phone number. Could you please share your "
    "order ID (it starts with DB) or the phone number used while ordering?"
)
UNKNOWN = "We are checking the latest status of your order and will update you shortly."
SIGN_OFF = "\n\nThanks,\nDaily Brew Support"


@dataclass(frozen=True)
class Reply:
    reply_type: ReplyType
    text: str
    warnings: list[str] = field(default_factory=list)


def _greeting(name: str | None) -> str:
    first = (name or "").split(" ")[0].strip()
    return f"Hi {first}," if first else "Hi there,"


def _body(order: Order) -> tuple[ReplyType, str, list[str]]:
    status = order.status.lower()
    if status == "packed":
        return ReplyType.PACKED, PACKED, []
    if status == "shipped":
        if order.courier and order.awb:
            return ReplyType.SHIPPED, SHIPPED.format(courier=order.courier, awb=order.awb), []
        if order.courier:
            return (
                ReplyType.SHIPPED_MISSING_TRACKING,
                SHIPPED_NO_AWB.format(courier=order.courier),
                ["AWB number is missing for this shipment. Check with the courier before sending."],
            )
        return (
            ReplyType.SHIPPED_MISSING_TRACKING,
            SHIPPED_NO_COURIER,
            [
                "Courier and AWB are missing for this shipment. Check with operations before sending."
            ],
        )
    if status == "delivered":
        return ReplyType.DELIVERED, DELIVERED, []
    if status == "returned":
        return ReplyType.RETURNED, RETURNED, []
    return (
        ReplyType.UNKNOWN_STATUS,
        UNKNOWN,
        [f"Unrecognised order status '{order.status}'. Verify manually before replying."],
    )


DELAY_WARNINGS = {
    "delayed": "Dispatched more than 7 days ago and still in transit. Check with the courier and "
    "consider escalating before sending.",
    "dispatch_unknown": "No dispatch date on record, so we cannot tell whether this shipment is "
    "late. Confirm with operations before promising a date.",
}


def build_reply(
    order: Order | None, customer_name: str | None, delay_state: str | None = None
) -> Reply:
    if order is None:
        return Reply(
            ReplyType.NO_ORDER,
            f"{_greeting(customer_name)}\n\n{NO_ORDER}{SIGN_OFF}",
            ["No order found for this phone number."],
        )
    reply_type, body, warnings = _body(order)
    if delay_state in DELAY_WARNINGS:
        warnings = [*warnings, DELAY_WARNINGS[delay_state]]
    text = f"{_greeting(customer_name)}\n\nRegarding order {order.order_id}: {body}{SIGN_OFF}"
    return Reply(reply_type, text, warnings)
