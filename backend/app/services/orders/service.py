from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Order
from app.repositories.order_repository import OrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.common import Page, PageParams
from app.schemas.orders import (
    CustomerOrderHistory,
    CustomerSummary,
    OrderOut,
    OrderSearchResponse,
    SearchType,
)
from app.services.orders.flags import days_since, delay_cutoff, has_missing_tracking, is_delayed
from app.services.orders.search import parse_search_query


class OrderService:
    def __init__(self, session: Session, now: datetime, threshold_days: int) -> None:
        self.orders = OrderRepository(session)
        self.tickets = TicketRepository(session)
        self.now = now
        self.threshold_days = threshold_days

    def to_out(self, order: Order) -> OrderOut:
        return OrderOut(
            order_id=order.order_id,
            customer_phone=order.customer_phone,
            customer_name=order.customer_name,
            created_at=order.created_at,
            status=order.status,
            courier=order.courier,
            awb=order.awb,
            pincode=order.pincode,
            items=order.items,
            total=order.total,
            is_delayed=is_delayed(order, self.now, self.threshold_days),
            days_since_created=days_since(order.created_at, self.now),
            missing_tracking=has_missing_tracking(order),
        )

    def _customer(self, phone: str, orders: Sequence[Order]) -> CustomerSummary:
        open_count = self.tickets.open_counts_for_phones([phone]).get(phone, 0)
        return CustomerSummary(
            phone=phone,
            # orders are newest first, so this is the most recent name on file
            name=orders[0].customer_name,
            total_orders=len(orders),
            open_tickets=open_count,
            has_multiple_open_tickets=open_count > 1,
        )

    def search(self, raw_query: str, requested: SearchType) -> OrderSearchResponse:
        parsed = parse_search_query(raw_query, requested)
        phone: str | None = None
        matched_order_id: str | None = None

        if parsed.search_type is SearchType.PHONE:
            phone = parsed.value
        else:
            lookup = (
                self.orders.get_by_order_id
                if parsed.search_type is SearchType.ORDER_ID
                else self.orders.get_by_awb
            )
            match = lookup(parsed.value)
            if match:
                phone, matched_order_id = match.customer_phone, match.order_id

        orders = self.orders.list_for_phone(phone) if phone else []
        if not orders:
            label = parsed.search_type.value.replace("_", " ")
            return OrderSearchResponse(
                query=parsed.value,
                search_type=parsed.search_type,
                found=False,
                orders=[],
                message=f"No orders found for {label} {parsed.value}.",
            )
        return OrderSearchResponse(
            query=parsed.value,
            search_type=parsed.search_type,
            found=True,
            matched_order_id=matched_order_id,
            customer=self._customer(orders[0].customer_phone, orders),
            orders=[self.to_out(o) for o in orders],
        )

    def get_order(self, order_id: str) -> OrderOut:
        order = self.orders.get_by_order_id(order_id.strip().upper())
        if not order:
            raise NotFoundError(f"Order {order_id} not found")
        return self.to_out(order)

    def history(self, order_id: str) -> CustomerOrderHistory:
        order = self.orders.get_by_order_id(order_id.strip().upper())
        if not order:
            raise NotFoundError(f"Order {order_id} not found")
        orders = self.orders.list_for_phone(order.customer_phone)
        return CustomerOrderHistory(
            customer=self._customer(order.customer_phone, orders),
            orders=[self.to_out(o) for o in orders],
        )

    def delayed(self, params: PageParams) -> Page[OrderOut]:
        cutoff = delay_cutoff(self.now, self.threshold_days)
        rows = self.orders.list_delayed(cutoff, params.offset, params.page_size)
        return params.build([self.to_out(o) for o in rows], self.orders.count_delayed(cutoff))
