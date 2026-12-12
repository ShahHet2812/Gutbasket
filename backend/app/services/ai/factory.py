from sqlalchemy import Engine

from app.core.config import Settings
from app.services.ai.assistant import AssistantAnswer, BrewBuddy
from app.services.ai.budget import SpendGuard
from app.services.ai.cache import LRUCache
from app.services.ai.knowledge_base import load_knowledge_base
from app.services.ai.pricing import load_pricing
from app.services.ai.providers import LLMProvider, build_provider
from app.services.ai.retriever import Retriever
from app.utils.clock import Clock, system_clock


def build_retriever(settings: Settings) -> Retriever:
    return Retriever(
        load_knowledge_base(settings.kb_dir),
        top_k=settings.retrieval_top_k,
        min_k=settings.retrieval_min_k,
        min_score=settings.retrieval_min_score,
        relative_cutoff=settings.retrieval_relative_cutoff,
    )


def build_brew_buddy(
    settings: Settings,
    provider: LLMProvider | None = None,
    use_cache: bool | None = None,
    use_budget: bool = True,
    clock: Clock = system_clock,
    engine: Engine | None = None,
) -> BrewBuddy:
    if use_budget and engine is None:
        raise ValueError("Chat budget requires a database engine")
    cache_on = settings.cache_enabled if use_cache is None else use_cache
    return BrewBuddy(
        retriever=build_retriever(settings),
        provider=provider or build_provider(settings),
        pricing=load_pricing(settings.pricing_file),
        cache=LRUCache[AssistantAnswer](settings.cache_max_entries) if cache_on else None,
        spend_guard=SpendGuard(settings.llm_daily_budget_inr, engine, clock)
        if use_budget and engine is not None
        else None,
        locale=settings.locale,
        market=settings.market,
    )
