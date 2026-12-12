from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import Cursor, Paging, Tickets, agent_staff
from app.schemas.common import CursorPage, Page
from app.schemas.tickets import MultiOpenCustomer, SuggestedReply, TicketOut, TicketStatusFilter

router = APIRouter(prefix="/tickets", tags=["tickets"], dependencies=[Depends(agent_staff)])

TicketIdPath = Annotated[str, Path(min_length=2, max_length=20, pattern=r"^[A-Za-z0-9]+$")]


@router.get("", response_model=CursorPage[TicketOut])
def list_tickets(
    service: Tickets,
    cursor: Cursor,
    status: TicketStatusFilter = TicketStatusFilter.OPEN,
    phone: Annotated[str | None, Query(max_length=20)] = None,
) -> CursorPage[TicketOut]:
    """Newest first. Each ticket carries the customer's latest order and open-ticket count."""
    return service.list_tickets(status, phone, cursor)


@router.get("/flags/multiple-open", response_model=Page[MultiOpenCustomer])
def multiple_open(service: Tickets, paging: Paging) -> Page[MultiOpenCustomer]:
    """Customers with more than one open ticket (closed tickets are not counted)."""
    return service.multiple_open(paging)


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(service: Tickets, ticket_id: TicketIdPath) -> TicketOut:
    return service.get(ticket_id)


@router.get("/{ticket_id}/suggested-reply", response_model=SuggestedReply)
def suggested_reply(service: Tickets, ticket_id: TicketIdPath) -> SuggestedReply:
    """Draft reply based on the customer's latest order. Agents edit and copy it; nothing is sent."""
    return service.suggested_reply(ticket_id)
