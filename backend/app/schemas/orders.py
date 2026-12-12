from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.common import ISTDateTime


class SearchType(StrEnum):
    AUTO = "auto"
    PHONE = "phone"
    ORDER_ID = "order_id"
    AWB = "awb"


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: str
    customer_phone: str
    customer_name: str
    created_at: ISTDateTime
    status: str
    courier: str | None
    awb: str | None
    pincode: str
    items: str
    total: int
    shipped_at: ISTDateTime | None
    # delayed: dispatched more than N days ago and still in transit; dispatch_unknown: shipped
    # but no dispatch date on record (kept out of the confirmed delayed count).
    delay_state: Literal["delayed", "in_transit", "dispatch_unknown", "not_in_transit"]
    is_delayed: bool
    is_delay_estimated: bool
    days_since_created: int
    days_since_shipped: int | None
    missing_tracking: bool


class CustomerSummary(BaseModel):
    phone: str
    name: str
    total_orders: int
    open_tickets: int
    has_multiple_open_tickets: bool


class AwbCandidate(BaseModel):
    """One of several customers' orders sharing an AWB. The agent picks by order ID."""

    order_id: str
    customer_name: str
    phone_last4: str
    created_at: ISTDateTime
    status: str
    courier: str | None


class OrderSearchResponse(BaseModel):
    query: str
    search_type: SearchType
    found: bool
    # The order the query identified (order ID / AWB search); None for phone searches.
    matched_order_id: str | None = None
    matched_order: OrderOut | None = None
    # Latest across the full history, including on later pages.
    latest_order_id: str | None = None
    customer: CustomerSummary | None = None
    orders: list[OrderOut]
    next_cursor: str | None = None
    ambiguous: bool = False
    candidates: list[AwbCandidate] = []
    message: str | None = None


class CustomerOrderHistory(BaseModel):
    customer: CustomerSummary
    orders: list[OrderOut]
    next_cursor: str | None = None
