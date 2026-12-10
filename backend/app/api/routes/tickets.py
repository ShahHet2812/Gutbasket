from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import Paging, Tickets
from app.schemas.common import Page
from app.schemas.tickets import MultiOpenCustomer, SuggestedReply, TicketOut, TicketStatusFilter

router = APIRouter(prefix="/tickets", tags=["tickets"])

TicketIdPath = Annotated[str, Path(min_length=2, max_length=20, pattern=r"^[A-Za-z0-9]+$")]


@router.get("", response_model=Page[TicketOut])
def list_tickets(
    service: Tickets,
    paging: Paging,
    status: TicketStatusFilter = TicketStatusFilter.OPEN,
    phone: Annotated[str | None, Query(max_length=20)] = None,
) -> Page[TicketOut]:
    return service.list_tickets(status, phone, paging)


@router.get("/flags/multiple-open", response_model=Page[MultiOpenCustomer])
def multiple_open(service: Tickets, paging: Paging) -> Page[MultiOpenCustomer]:
    """Customers with more than one open ticket (closed tickets are not counted)."""
    return service.multiple_open(paging)


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(service: Tickets, ticket_id: TicketIdPath) -> TicketOut:
    return service.get(ticket_id)


@router.get("/{ticket_id}/suggested-reply", response_model=SuggestedReply)
def suggested_reply(service: Tickets, ticket_id: TicketIdPath) -> SuggestedReply:
    """Draft reply based on the customer's latest order. Agents edit it before sending."""
    return service.suggested_reply(ticket_id)
