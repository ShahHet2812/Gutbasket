from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Order, Ticket
from app.repositories.order_repository import OrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.common import (
    CursorPage,
    CursorParams,
    Page,
    PageParams,
    decode_cursor,
    encode_cursor,
)
from app.schemas.tickets import MultiOpenCustomer, SuggestedReply, TicketOut, TicketStatusFilter
from app.services.orders.flags import delay_state
from app.services.orders.service import OrderService
from app.services.tickets.replies import build_reply
from app.utils.phone import normalize_phone


class TicketService:
    def __init__(self, session: Session, now: datetime, threshold_days: int) -> None:
        self.tickets = TicketRepository(session)
        self.orders = OrderRepository(session)
        self.order_service = OrderService(session, now, threshold_days)

    def _enrich(self, tickets: Sequence[Ticket]) -> tuple[list[TicketOut], dict[str, Order]]:
        """Two queries for any number of tickets: latest order per phone, open count per phone."""
        phones = sorted({t.customer_phone for t in tickets})
        latest = self.orders.latest_for_phones(phones)
        open_counts = self.tickets.open_counts_for_phones(phones)
        out = []
        for t in tickets:
            order = latest.get(t.customer_phone)
            open_count = open_counts.get(t.customer_phone, 0)
            out.append(
                TicketOut(
                    ticket_id=t.ticket_id,
                    customer_phone=t.customer_phone,
                    customer_name=order.customer_name if order else None,
                    created_at=t.created_at,
                    channel=t.channel,
                    message=t.message,
                    status=t.status,
                    open_ticket_count=open_count,
                    has_multiple_open_tickets=open_count > 1,
                    latest_order=self.order_service.to_out(order) if order else None,
                )
            )
        return out, latest

    def list_tickets(
        self, status: TicketStatusFilter, phone: str | None, params: CursorParams
    ) -> CursorPage[TicketOut]:
        status_value = None if status is TicketStatusFilter.ALL else status.value
        phone_value = (normalize_phone(phone) or phone.strip()) if phone else None
        before = None
        if params.cursor:
            created_at, ticket_id = decode_cursor(params.cursor, (datetime, str))
            before = (created_at, ticket_id)
        rows = self.tickets.list_filtered(status_value, phone_value, before, params.limit + 1)
        next_cursor = None
        if len(rows) > params.limit:
            rows = rows[: params.limit]
            next_cursor = encode_cursor([rows[-1].created_at, rows[-1].ticket_id])
        items, _ = self._enrich(rows)
        return CursorPage[TicketOut](
            items=items,
            total=self.tickets.count(status_value, phone_value),
            limit=params.limit,
            next_cursor=next_cursor,
        )

    def _get(self, ticket_id: str) -> Ticket:
        ticket = self.tickets.get(ticket_id.strip().upper())
        if not ticket:
            raise NotFoundError(f"Ticket {ticket_id} not found")
        return ticket

    def get(self, ticket_id: str) -> TicketOut:
        return self._enrich([self._get(ticket_id)])[0][0]

    def suggested_reply(self, ticket_id: str) -> SuggestedReply:
        """The latest order is resolved once and reused for both the view and the draft."""
        enriched, latest = self._enrich([self._get(ticket_id)])
        ticket = enriched[0]
        order = latest.get(ticket.customer_phone)
        state = (
            delay_state(order, self.order_service.now, self.order_service.threshold_days)
            if order
            else None
        )
        reply = build_reply(order, ticket.customer_name, state)
        return SuggestedReply(
            ticket_id=ticket.ticket_id,
            ticket_status=ticket.status,
            customer_name=ticket.customer_name,
            latest_order=ticket.latest_order,
            reply_type=reply.reply_type,
            reply=reply.text,
            warnings=reply.warnings,
        )

    def multiple_open(self, params: PageParams) -> Page[MultiOpenCustomer]:
        rows = self.tickets.customers_with_multiple_open(params.offset, params.page_size)
        names = self.orders.latest_for_phones([phone for phone, *_ in rows])
        items = [
            MultiOpenCustomer(
                customer_phone=phone,
                customer_name=names[phone].customer_name if phone in names else None,
                open_ticket_count=count,
                ticket_ids=ids,
                last_ticket_at=last,  # type: ignore[arg-type]
            )
            for phone, count, ids, last in rows
        ]
        return params.build(items, self.tickets.count_customers_with_multiple_open())
