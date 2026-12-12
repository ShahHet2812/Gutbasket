"""Optimised Brew Buddy pipeline.

question
  ├─ medical concern? ─────────────► fixed doctor referral citing kb-003 (no LLM call);
  │                                   adds the support next step if it is also about an order
  ├─ order-status rule? ───────────► fixed support hand-over (no LLM call)
  ├─ BM25 retrieval of 2–3 entries
  ├─ low confidence? ──────────────► out-of-scope reply with the support contact (no LLM call)
  ├─ cache hit? ───────────────────► cached LLM answer (no LLM call, no cost)
  ├─ daily budget used up? ────────► fallback reply (no LLM call)
  └─ LLM with only the retrieved entries
"""

import logging
import threading
import time
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from typing import Literal

from app.services.ai.cache import CacheContext, LRUCache, is_cacheable_question, make_cache_key
from app.services.ai.intents import (
    BUDGET_FALLBACK,
    ERROR_FALLBACK,
    OUT_OF_SCOPE,
    is_angry,
    is_medical_question,
    is_order_status_question,
    medical_referral_message,
    order_handover_message,
)
from app.services.ai.knowledge_base import corpus_hash
from app.services.ai.pricing import PricingTable, cost_usd
from app.services.ai.prompts import PROMPT_VERSION, build_system_prompt, wrap_customer_message
from app.services.ai.providers import LLMError, LLMProvider, estimate_tokens
from app.services.ai.retriever import Retriever
from app.utils.clock import Clock, system_clock

logger = logging.getLogger("brew_buddy")

Route = Literal[
    "llm",
    "order_handover",
    "medical_referral",
    "out_of_scope",
    "error_fallback",
    "budget_exhausted",
]
UsageSource = Literal["provider", "estimated", "none", "unknown"]
HEALTH_SAFETY_KB_ID = "kb-003"
ORDER_POLICY_KB_IDS = ("kb-004", "kb-019")
SUPPORT_KB_ID = "kb-019"


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    score: float
    # "retrieved": chosen by BM25 and sent to the model; "policy": the fixed reply restates it.
    kind: Literal["retrieved", "policy"] = "retrieved"


@dataclass(frozen=True)
class AssistantAnswer:
    question: str
    answer: str
    route: Route
    sources: list[Source] = field(default_factory=list)
    llm_called: bool = False
    cached: bool = False
    medical: bool = False
    provider_attempts: int = 0
    retries: int = 0
    # None = unknown (a failed call the provider may have billed); 0 = genuinely no call.
    input_tokens: int | None = 0
    output_tokens: int | None = 0
    usage_source: UsageSource = "none"
    latency_s: float = 0.0
    cost_usd: float | None = 0.0
    cost_inr: float | None = 0.0
    provider: str = ""
    model: str = ""
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class SpendGuard:
    """Per-day (India time) running total of measured LLM spend in ₹."""

    def __init__(self, daily_budget_inr: float, clock: Clock = system_clock) -> None:
        self.daily_budget_inr = daily_budget_inr
        self.clock = clock
        self._day: date | None = None
        self._spent = 0.0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        today = self.clock().date()
        if today != self._day:
            self._day, self._spent = today, 0.0

    def exhausted(self) -> bool:
        if self.daily_budget_inr <= 0:
            return False
        with self._lock:
            self._roll()
            return self._spent >= self.daily_budget_inr

    def record(self, inr: float) -> None:
        with self._lock:
            self._roll()
            self._spent += inr

    @property
    def spent_today_inr(self) -> float:
        with self._lock:
            self._roll()
            return self._spent


@dataclass
class AssistantStats:
    routes: Counter[str] = field(default_factory=Counter)
    provider_attempts: int = 0
    provider_successes: int = 0
    provider_failures: int = 0
    cache_hits: int = 0
    consecutive_failures: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    DEGRADED_AFTER = 3

    def record(self, answer: AssistantAnswer) -> None:
        with self._lock:
            self.routes[answer.route] += 1
            self.provider_attempts += answer.provider_attempts
            self.provider_successes += int(answer.llm_called)
            self.provider_failures += int(answer.route == "error_fallback")
            self.cache_hits += int(answer.cached)
            if answer.llm_called:
                self.consecutive_failures = 0
            elif answer.route == "error_fallback":
                self.consecutive_failures += 1

    @property
    def degraded(self) -> bool:
        return self.consecutive_failures >= self.DEGRADED_AFTER

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "routes": dict(self.routes),
                "provider_attempts": self.provider_attempts,
                "provider_successes": self.provider_successes,
                "provider_failures": self.provider_failures,
                "consecutive_failures": self.consecutive_failures,
                "cache_hits": self.cache_hits,
            }


class BrewBuddy:
    def __init__(
        self,
        retriever: Retriever,
        provider: LLMProvider,
        pricing: PricingTable | None,
        cache: LRUCache[AssistantAnswer] | None = None,
        spend_guard: SpendGuard | None = None,
        locale: str = "en-IN",
        market: str = "IN",
    ) -> None:
        self.retriever = retriever
        self.provider = provider
        self.pricing = pricing
        self.cache = cache
        self.spend_guard = spend_guard
        self.stats = AssistantStats()
        self.cache_context = CacheContext(
            provider=provider.name,
            model=provider.model,
            prompt_version=PROMPT_VERSION,
            kb_hash=corpus_hash(retriever.entries),
            locale=locale,
            market=market,
        )

    @property
    def provider_status(self) -> Literal["ok", "degraded", "offline_mock"]:
        if self.provider.name == "mock":
            return "offline_mock"
        return "degraded" if self.stats.degraded else "ok"

    def _cost(self, input_tokens: int, output_tokens: int) -> tuple[float | None, float | None]:
        price = self.pricing.get(self.provider.model) if self.pricing else None
        if price is None or self.pricing is None:
            return None, None
        usd = cost_usd(price, input_tokens, output_tokens)
        return usd, usd * self.pricing.usd_to_inr

    def _policy_sources(self, ids: tuple[str, ...]) -> list[Source]:
        return [
            Source(kb_id, self.retriever.by_id[kb_id].title, 0.0, "policy")
            for kb_id in ids
            if kb_id in self.retriever.by_id
        ]

    def _finish(self, result: AssistantAnswer, started: float) -> AssistantAnswer:
        result = replace(result, latency_s=time.perf_counter() - started)
        self.stats.record(result)
        logger.info(
            "brew_buddy_answer",
            extra={
                # Length only: customer messages can contain phone numbers and names, and a
                # plain hash of a short message is reversible by brute force.
                "question_chars": len(result.question),
                "route": result.route,
                "kb_ids": [s.id for s in result.sources],
                "llm_called": result.llm_called,
                "cached": result.cached,
                "provider_attempts": result.provider_attempts,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "usage_source": result.usage_source,
                "latency_s": round(result.latency_s, 4),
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

        if is_medical_question(question):
            ids = (
                (HEALTH_SAFETY_KB_ID, *ORDER_POLICY_KB_IDS)
                if is_order_status_question(question)
                else (HEALTH_SAFETY_KB_ID,)
            )
            return self._finish(
                replace(
                    base,
                    answer=medical_referral_message(question),
                    route="medical_referral",
                    medical=True,
                    sources=self._policy_sources(ids),
                ),
                started,
            )

        if is_order_status_question(question):
            return self._finish(
                replace(
                    base,
                    answer=order_handover_message(question),
                    route="order_handover",
                    sources=self._policy_sources(ORDER_POLICY_KB_IDS),
                ),
                started,
            )

        retrieval = self.retriever.retrieve(question)
        if not retrieval.confident:
            return self._finish(
                replace(
                    base,
                    answer=OUT_OF_SCOPE,
                    route="out_of_scope",
                    sources=self._policy_sources((SUPPORT_KB_ID,)),
                ),
                started,
            )
        sources = [
            Source(se.entry.id, se.entry.title, round(se.score, 3)) for se in retrieval.entries
        ]
        base = replace(base, sources=sources)

        cacheable = self.cache is not None and is_cacheable_question(question)
        cache_key = make_cache_key(question, self.cache_context, [s.id for s in sources])
        if cacheable and self.cache is not None and (hit := self.cache.get(cache_key)) is not None:
            return self._finish(
                replace(
                    hit,
                    question=question,
                    cached=True,
                    llm_called=False,
                    provider_attempts=0,
                    retries=0,
                    input_tokens=0,
                    output_tokens=0,
                    usage_source="none",
                    cost_usd=0.0,
                    cost_inr=0.0,
                ),
                started,
            )

        if self.spend_guard is not None and self.spend_guard.exhausted():
            return self._finish(
                replace(base, answer=BUDGET_FALLBACK, route="budget_exhausted"), started
            )

        system = build_system_prompt([se.entry for se in retrieval.entries], is_angry(question))
        user = wrap_customer_message(question)
        try:
            response = self.provider.generate(system, user)
        except LLMError as exc:
            if exc.maybe_billed and self.spend_guard is not None:
                # Unknown usage: charge the budget a pessimistic estimate.
                worst_in = estimate_tokens(system + user) * 2
                _, worst_inr = self._cost(worst_in, getattr(self.provider, "max_tokens", 400))
                self.spend_guard.record(worst_inr or 0.0)
            return self._finish(
                replace(
                    base,
                    answer=ERROR_FALLBACK,
                    route="error_fallback",
                    error=exc.code,
                    provider_attempts=exc.attempts,
                    retries=max(0, exc.attempts - 1),
                    input_tokens=None if exc.maybe_billed else 0,
                    output_tokens=None if exc.maybe_billed else 0,
                    usage_source="unknown" if exc.maybe_billed else "none",
                    cost_usd=None if exc.maybe_billed else 0.0,
                    cost_inr=None if exc.maybe_billed else 0.0,
                ),
                started,
            )

        # Only provider-reported usage is priced: mock estimates cost nothing and prove nothing.
        usd, inr = (
            self._cost(response.input_tokens, response.output_tokens)
            if response.usage_source == "provider"
            else (None, None)
        )
        if self.spend_guard is not None and inr is not None:
            self.spend_guard.record(inr)
        result = replace(
            base,
            answer=response.text,
            llm_called=True,
            provider_attempts=response.attempts,
            retries=response.retries,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            usage_source=response.usage_source,
            cost_usd=usd,
            cost_inr=inr,
        )
        if cacheable and self.cache is not None:
            # Stored without the customer's wording; the hit path re-attaches the new question.
            self.cache.set(cache_key, replace(result, question=""))
        return self._finish(result, started)
