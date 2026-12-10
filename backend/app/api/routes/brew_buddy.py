from fastapi import APIRouter

from app.api.deps import Assistant, SettingsDep
from app.schemas.brew_buddy import BrewBuddyHealth, ChatRequest, ChatResponse

router = APIRouter(prefix="/brew-buddy", tags=["brew-buddy"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, assistant: Assistant) -> ChatResponse:
    """Answer one customer question. Stateless: each message is answered independently."""
    result = assistant.answer(body.message)
    return ChatResponse.model_validate(
        {k: v for k, v in result.to_dict().items() if k != "question"}
    )


@router.get("/health", response_model=BrewBuddyHealth)
def brew_buddy_health(assistant: Assistant, settings: SettingsDep) -> BrewBuddyHealth:
    return BrewBuddyHealth(
        provider=assistant.provider.name,
        model=assistant.provider.model,
        api_key_configured=settings.api_key_configured,
        kb_entries=len(assistant.retriever.entries),
        cache_enabled=assistant.cache is not None,
        mock_mode=assistant.provider.name == "mock",
    )
