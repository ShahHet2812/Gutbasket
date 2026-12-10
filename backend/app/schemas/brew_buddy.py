from typing import Literal

from pydantic import BaseModel, Field, field_validator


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


class ChatResponse(BaseModel):
    answer: str
    route: Literal["llm", "order_handover", "out_of_scope", "error_fallback"]
    sources: list[SourceOut]
    llm_called: bool
    cached: bool
    medical: bool
    input_tokens: int
    output_tokens: int
    usage_source: Literal["provider", "estimated", "none"]
    latency_s: float
    cost_usd: float | None
    cost_inr: float | None
    provider: str
    model: str
    error: str | None


class BrewBuddyHealth(BaseModel):
    provider: str
    model: str
    api_key_configured: bool
    kb_entries: int
    cache_enabled: bool
    mock_mode: bool
