from enum import StrEnum

from pydantic import BaseModel

from app.schemas.common import ISTDateTime
from app.schemas.orders import OrderOut


class TicketStatusFilter(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    ALL = "all"


class ReplyType(StrEnum):
    PACKED = "packed"
    SHIPPED = "shipped"
    SHIPPED_MISSING_TRACKING = "shipped_missing_tracking"
    DELIVERED = "delivered"
    RETURNED = "returned"
    NO_ORDER = "no_order"
    UNKNOWN_STATUS = "unknown_status"


class TicketOut(BaseModel):
    ticket_id: str
    customer_phone: str
    customer_name: str | None
    created_at: ISTDateTime
    channel: str
    message: str
    status: str
    open_ticket_count: int
    has_multiple_open_tickets: bool
    latest_order: OrderOut | None


class SuggestedReply(BaseModel):
    ticket_id: str
    ticket_status: str
    customer_name: str | None
    latest_order: OrderOut | None
    reply_type: ReplyType
    reply: str
    warnings: list[str]


class MultiOpenCustomer(BaseModel):
    customer_phone: str
    customer_name: str | None
    open_ticket_count: int
    ticket_ids: list[str]
    last_ticket_at: ISTDateTime
