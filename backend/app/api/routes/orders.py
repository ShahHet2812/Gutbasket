from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import Cursor, Orders, agent_staff
from app.schemas.common import CursorPage
from app.schemas.orders import CustomerOrderHistory, OrderOut, OrderSearchResponse, SearchType

router = APIRouter(prefix="/orders", tags=["orders"], dependencies=[Depends(agent_staff)])

OrderIdPath = Annotated[str, Path(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9]+$")]


@router.get("/search", response_model=OrderSearchResponse)
def search_orders(
    service: Orders,
    cursor: Cursor,
    q: Annotated[str, Query(max_length=100, description="Phone, order ID or AWB")],
    type: Annotated[SearchType, Query(description="auto-detects when omitted")] = SearchType.AUTO,
) -> OrderSearchResponse:
    """Find a customer by phone, order ID or AWB and page through their orders, newest first
    (ties by order ID). An AWB shared by several customers returns candidates instead."""
    return service.search(q, type, cursor)


# Declared before /{order_id} so "flags" is not captured as an order ID.
@router.get("/flags/delayed", response_model=CursorPage[OrderOut])
def delayed_orders(service: Orders, cursor: Cursor) -> CursorPage[OrderOut]:
    """Shipped orders dispatched more than N days (default 7) ago, oldest dispatch first."""
    return service.delayed(cursor)


@router.get("/flags/dispatch-unknown", response_model=CursorPage[OrderOut])
def dispatch_unknown_orders(service: Orders, cursor: Cursor) -> CursorPage[OrderOut]:
    """Shipped orders with no dispatch date on record: cannot be classed as delayed or on time."""
    return service.dispatch_unknown(cursor)


@router.get("/flags/missing-tracking", response_model=CursorPage[OrderOut])
def missing_tracking_orders(service: Orders, cursor: Cursor) -> CursorPage[OrderOut]:
    """Shipped orders without a courier or AWB on record, oldest first."""
    return service.missing_tracking(cursor)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(service: Orders, order_id: OrderIdPath) -> OrderOut:
    return service.get_order(order_id)


@router.get("/{order_id}/history", response_model=CustomerOrderHistory)
def order_history(service: Orders, order_id: OrderIdPath, cursor: Cursor) -> CustomerOrderHistory:
    """Page through orders for the customer who placed `order_id`, newest first."""
    return service.history(order_id, cursor)
