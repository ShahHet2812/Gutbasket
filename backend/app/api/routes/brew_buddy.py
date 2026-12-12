from fastapi import APIRouter, Request

from app.api.deps import AdminStaff, AgentStaff, Assistant, SettingsDep
from app.core.errors import ForbiddenError, InvalidInputError, RateLimitedError
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.brew_buddy import (
    BrewBuddyHealth,
    ChatRequest,
    ChatResponse,
    PendingHold,
    PublicChatResponse,
    Reconciled,
    Reconciliation,
)
from app.utils.clock import as_ist

router = APIRouter(prefix="/brew-buddy", tags=["brew-buddy"])
public_router = APIRouter(prefix="/public", tags=["public"])


def _limit(request: Request, key: str) -> None:
    limiter: SlidingWindowLimiter = request.app.state.chat_limiter
    if not limiter.allow(key):
        raise RateLimitedError("Too many messages. Please wait a minute and try again.")


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest, assistant: Assistant, staff: AgentStaff, request: Request
) -> ChatResponse:
    """Staff console: the answer plus routing, sources, usage and cost. Stateless per message."""
    _limit(request, f"staff:{staff.email}")
    result = assistant.answer(body.message)
    return ChatResponse.model_validate(
        {k: v for k, v in result.to_dict().items() if k != "question"}
    )


@router.get("/health", response_model=BrewBuddyHealth)
def brew_buddy_health(
    assistant: Assistant, settings: SettingsDep, _: AgentStaff
) -> BrewBuddyHealth:
    return BrewBuddyHealth(
        provider=assistant.provider.name,
        model=assistant.provider.model,
        api_key_configured=settings.api_key_configured,
        kb_entries=len(assistant.retriever.entries),
        cache_enabled=assistant.cache is not None,
        mock_mode=assistant.provider.name == "mock",
        provider_status=assistant.provider_status,
        daily_budget_inr=settings.llm_daily_budget_inr,
        spent_today_inr=assistant.spend_guard.spent_today_inr if assistant.spend_guard else 0.0,
    )


@public_router.post("/chat", response_model=PublicChatResponse)
def public_chat(body: ChatRequest, assistant: Assistant, request: Request) -> PublicChatResponse:
    """Customer-facing chat (website widget). Returns the answer only; no diagnostics.
    Rate-limited per client address; put the real customer channel's own limits in front."""
    client = request.client.host if request.client else "unknown"
    _limit(request, f"public:{client}")
    return PublicChatResponse(answer=assistant.answer(body.message).answer)


@router.get("/holds")
def pending_holds(assistant: Assistant, staff: AdminStaff) -> list[PendingHold]:
    guard = assistant.spend_guard
    if not guard or staff.demo:
        return []
    return [
        PendingHold(
            id=h.id, reserved_at=as_ist(h.reserved_at), reserved_inr=h.reserved_units / 1_000_000
        )
        for h in guard.pending()
    ]


@router.post("/holds/{hold_id}/reconcile")
def reconcile(
    hold_id: str, body: Reconciliation, assistant: Assistant, staff: AdminStaff
) -> Reconciled:
    if staff.demo or not assistant.spend_guard:
        raise ForbiddenError("Reconciliation requires a signed-in administrator.")
    if not assistant.spend_guard.reconcile(hold_id, body.actual_inr, staff.email):
        raise InvalidInputError("Hold is no longer eligible. Refresh the list.")
    return Reconciled(id=hold_id, actual_inr=body.actual_inr)
