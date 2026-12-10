"""Optimised Brew Buddy pipeline.

question
  ├─ order-status rule? ──────────► fixed hand-over reply (no LLM call)
  ├─ BM25 retrieval (+ force kb-003 for health questions)
  ├─ low confidence & not medical? ► safe out-of-scope reply (no LLM call)
  ├─ cache hit? ───────────────────► cached LLM answer (no LLM call)
  └─ LLM with only the 2–3 retrieved entries
"""

import hashlib
import logging
import time
from dataclasses import asdict, dataclass, field, replace
from typing import Literal

from app.services.ai.cache import LRUCache, make_cache_key
from app.services.ai.intents import (
    ERROR_FALLBACK,
    MEDICAL_FALLBACK,
    OUT_OF_SCOPE,
    is_angry,
    is_medical_question,
    is_order_status_question,
    order_handover_message,
)
from app.services.ai.pricing import PricingTable, cost_usd
from app.services.ai.prompts import PROMPT_VERSION, build_system_prompt, wrap_customer_message
from app.services.ai.providers import LLMError, LLMProvider
from app.services.ai.retriever import Retriever

logger = logging.getLogger("brew_buddy")

Route = Literal["llm", "order_handover", "out_of_scope", "error_fallback"]
HEALTH_SAFETY_KB_ID = "kb-003"


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    score: float


@dataclass(frozen=True)
class AssistantAnswer:
    question: str
    answer: str
    route: Route
    sources: list[Source] = field(default_factory=list)
    llm_called: bool = False
    cached: bool = False
    medical: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    usage_source: Literal["provider", "estimated", "none"] = "none"
    latency_s: float = 0.0
    cost_usd: float | None = 0.0
    cost_inr: float | None = 0.0
    provider: str = ""
    model: str = ""
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class BrewBuddy:
    def __init__(
        self,
        retriever: Retriever,
        provider: LLMProvider,
        pricing: PricingTable | None,
        cache: LRUCache[AssistantAnswer] | None = None,
    ) -> None:
        self.retriever = retriever
        self.provider = provider
        self.pricing = pricing
        self.cache = cache

    def _cost(self, input_tokens: int, output_tokens: int) -> tuple[float | None, float | None]:
        price = self.pricing.get(self.provider.model) if self.pricing else None
        if price is None or self.pricing is None:
            return None, None
        usd = cost_usd(price, input_tokens, output_tokens)
        return round(usd, 8), round(usd * self.pricing.usd_to_inr, 6)

    def _finish(self, result: AssistantAnswer, started: float) -> AssistantAnswer:
        result = replace(result, latency_s=round(time.perf_counter() - started, 3))
        logger.info(
            "brew_buddy_answer",
            extra={
                # Hash, not text: customer messages can contain personal details.
                "question_sha": hashlib.sha256(result.question.encode()).hexdigest()[:12],
                "question_chars": len(result.question),
                "route": result.route,
                "kb_ids": [s.id for s in result.sources],
                "llm_called": result.llm_called,
                "cached": result.cached,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "usage_source": result.usage_source,
                "latency_s": result.latency_s,
                "cost_usd": result.cost_usd,
                "provider": result.provider,
                "model": result.model,
                "error": result.error,
            },
        )
        return result

    def answer(self, question: str) -> AssistantAnswer:
        started = time.perf_counter()
        question = question.strip()
        base = AssistantAnswer(
            question=question,
            answer="",
            route="llm",
            provider=self.provider.name,
            model=self.provider.model,
        )

        if is_order_status_question(question):
            return self._finish(
                replace(base, answer=order_handover_message(question), route="order_handover"),
                started,
            )

        medical = is_medical_question(question)
        retrieval = self.retriever.retrieve(
            question, force_ids=(HEALTH_SAFETY_KB_ID,) if medical else ()
        )
        sources = [
            Source(se.entry.id, se.entry.title, round(se.score, 3)) for se in retrieval.entries
        ]
        base = replace(base, sources=sources, medical=medical)

        if not retrieval.confident and not medical:
            return self._finish(
                replace(base, answer=OUT_OF_SCOPE, route="out_of_scope", sources=[]), started
            )

        cache_key = make_cache_key(
            question,
            self.provider.name,
            self.provider.model,
            PROMPT_VERSION,
            [s.id for s in sources],
        )
        if self.cache is not None and (hit := self.cache.get(cache_key)) is not None:
            return self._finish(
                replace(
                    hit,
                    question=question,
                    cached=True,
                    llm_called=False,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    cost_inr=0.0,
                ),
                started,
            )

        system = build_system_prompt([se.entry for se in retrieval.entries], is_angry(question))
        try:
            response = self.provider.generate(system, wrap_customer_message(question))
        except LLMError as exc:
            return self._finish(
                replace(
                    base,
                    answer=MEDICAL_FALLBACK if medical else ERROR_FALLBACK,
                    route="error_fallback",
                    error=exc.code,
                ),
                started,
            )

        usd, inr = self._cost(response.input_tokens, response.output_tokens)
        result = replace(
            base,
            answer=response.text,
            llm_called=True,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            usage_source=response.usage_source,
            cost_usd=usd,
            cost_inr=inr,
        )
        if self.cache is not None:
            self.cache.set(cache_key, result)
        return self._finish(result, started)
