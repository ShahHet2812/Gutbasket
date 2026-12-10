from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import Orders, Paging
from app.schemas.common import Page
from app.schemas.orders import CustomerOrderHistory, OrderOut, OrderSearchResponse, SearchType

router = APIRouter(prefix="/orders", tags=["orders"])

OrderIdPath = Annotated[str, Path(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9]+$")]


@router.get("/search", response_model=OrderSearchResponse)
def search_orders(
    service: Orders,
    q: Annotated[str, Query(max_length=100, description="Phone, order ID or AWB")],
    type: Annotated[SearchType, Query(description="auto-detects when omitted")] = SearchType.AUTO,
) -> OrderSearchResponse:
    """Find a customer by phone, order ID or AWB and return all their orders, newest first."""
    return service.search(q, type)


# Declared before /{order_id} so "flags" is not captured as an order ID.
@router.get("/flags/delayed", response_model=Page[OrderOut])
def delayed_orders(service: Orders, paging: Paging) -> Page[OrderOut]:
    """Orders with status 'shipped' created more than N days (default 7) before now."""
    return service.delayed(paging)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(service: Orders, order_id: OrderIdPath) -> OrderOut:
    return service.get_order(order_id)


@router.get("/{order_id}/history", response_model=CustomerOrderHistory)
def order_history(service: Orders, order_id: OrderIdPath) -> CustomerOrderHistory:
    """All orders for the customer who placed `order_id`, newest first."""
    return service.history(order_id)
