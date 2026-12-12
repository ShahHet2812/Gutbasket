from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Order
from app.repositories.order_repository import OrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.common import CursorPage, CursorParams, decode_cursor, encode_cursor
from app.schemas.orders import (
    AwbCandidate,
    CustomerOrderHistory,
    CustomerSummary,
    OrderOut,
    OrderSearchResponse,
    SearchType,
)
from app.services.orders.flags import days_since, delay_cutoff, delay_state, has_missing_tracking
from app.services.orders.search import parse_search_query
from app.utils.clock import to_business_time


class OrderService:
    def __init__(self, session: Session, now: datetime, threshold_days: int) -> None:
        self.orders = OrderRepository(session)
        self.tickets = TicketRepository(session)
        self.now = to_business_time(now)
        self.threshold_days = threshold_days

    def to_out(self, order: Order) -> OrderOut:
        state = delay_state(order, self.now, self.threshold_days)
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
            shipped_at=order.shipped_at,
            delay_state=state,
            is_delayed=state == "delayed",
            days_since_created=days_since(order.created_at, self.now),
            days_since_shipped=days_since(order.shipped_at, self.now) if order.shipped_at else None,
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
        elif parsed.search_type is SearchType.ORDER_ID:
            match = self.orders.get_by_order_id(parsed.value)
            if match:
                phone, matched_order_id = match.customer_phone, match.order_id
        else:
            matches = self.orders.list_by_awb(parsed.value)
            if len({m.customer_phone for m in matches}) > 1:
                return OrderSearchResponse(
                    query=parsed.value,
                    search_type=parsed.search_type,
                    found=False,
                    orders=[],
                    ambiguous=True,
                    candidates=[
                        AwbCandidate(
                            order_id=m.order_id,
                            customer_name=m.customer_name,
                            phone_last4=m.customer_phone[-4:],
                            created_at=m.created_at,
                            status=m.status,
                            courier=m.courier,
                        )
                        for m in matches
                    ],
                    message=(
                        f"AWB {parsed.value} is on orders for {len({m.customer_phone for m in matches})} "
                        "different customers. Choose the order to open."
                    ),
                )
            if matches:
                # Same customer on every match: the newest order carrying this AWB.
                phone, matched_order_id = matches[0].customer_phone, matches[0].order_id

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
            latest_order_id=orders[0].order_id,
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

    def _cursor_page(
        self, rows: Sequence[Order], params: CursorParams, total: int, key: str
    ) -> CursorPage[OrderOut]:
        has_more = len(rows) > params.limit
        rows = rows[: params.limit]
        next_cursor = None
        if has_more:
            last = rows[-1]
            next_cursor = encode_cursor([getattr(last, key), last.order_id])
        return CursorPage[OrderOut](
            items=[self.to_out(o) for o in rows],
            total=total,
            limit=params.limit,
            next_cursor=next_cursor,
        )

    def delayed(self, params: CursorParams) -> CursorPage[OrderOut]:
        cutoff = delay_cutoff(self.now, self.threshold_days)
        after = None
        if params.cursor:
            shipped_at, order_id = decode_cursor(params.cursor, (datetime, str))
            after = (shipped_at, order_id)
        rows = self.orders.list_delayed(cutoff, after, params.limit + 1)
        return self._cursor_page(rows, params, self.orders.count_delayed(cutoff), "shipped_at")

    def dispatch_unknown(self, params: CursorParams) -> CursorPage[OrderOut]:
        after = None
        if params.cursor:
            created_at, order_id = decode_cursor(params.cursor, (datetime, str))
            after = (created_at, order_id)
        rows = self.orders.list_dispatch_unknown(after, params.limit + 1)
        return self._cursor_page(rows, params, self.orders.count_dispatch_unknown(), "created_at")

    def missing_tracking(self, params: CursorParams) -> CursorPage[OrderOut]:
        after = None
        if params.cursor:
            created_at, order_id = decode_cursor(params.cursor, (datetime, str))
            after = (created_at, order_id)
        rows = self.orders.list_missing_tracking(after, params.limit + 1)
        return self._cursor_page(rows, params, self.orders.count_missing_tracking(), "created_at")
