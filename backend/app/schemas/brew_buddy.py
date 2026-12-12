from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Route = Literal[
    "llm",
    "order_handover",
    "medical_referral",
    "out_of_scope",
    "error_fallback",
    "budget_exhausted",
]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value.strip()


class SourceOut(BaseModel):
    id: str
    title: str
    score: float
    kind: Literal["retrieved", "policy"]


class ChatResponse(BaseModel):
    """Staff view: the answer plus how it was produced. Not for customer-facing surfaces."""

    answer: str
    route: Route
    sources: list[SourceOut]
    llm_called: bool
    cached: bool
    medical: bool
    provider_attempts: int
    retries: int
    input_tokens: int | None
    output_tokens: int | None
    usage_source: Literal["provider", "estimated", "none", "unknown"]
    latency_s: float
    cost_usd: float | None
    cost_inr: float | None
    provider: str
    model: str
    error: str | None


class PublicChatResponse(BaseModel):
    """Customer view: the answer only. Routing, sources, usage and cost stay internal."""

    answer: str


class BrewBuddyHealth(BaseModel):
    provider: str
    model: str
    api_key_configured: bool
    kb_entries: int
    cache_enabled: bool
    mock_mode: bool
    provider_status: Literal["ok", "degraded", "offline_mock"]
    daily_budget_inr: float
    spent_today_inr: float


class PendingHold(BaseModel):
    id: str
    reserved_at: datetime
    reserved_inr: float


class Reconciliation(BaseModel):
    actual_inr: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    provider_verified: Literal[True]


class Reconciled(BaseModel):
    id: str
    actual_inr: float
