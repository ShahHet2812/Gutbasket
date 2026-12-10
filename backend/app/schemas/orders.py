from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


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
    created_at: datetime
    status: str
    courier: str | None
    awb: str | None
    pincode: str
    items: str
    total: int
    is_delayed: bool
    days_since_created: int
    missing_tracking: bool


class CustomerSummary(BaseModel):
    phone: str
    name: str
    total_orders: int
    open_tickets: int
    has_multiple_open_tickets: bool


class OrderSearchResponse(BaseModel):
    query: str
    search_type: SearchType
    found: bool
    matched_order_id: str | None = None
    customer: CustomerSummary | None = None
    orders: list[OrderOut]
    message: str | None = None


class CustomerOrderHistory(BaseModel):
    customer: CustomerSummary
    orders: list[OrderOut]
