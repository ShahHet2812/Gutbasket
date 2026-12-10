from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import Dashboard, Now, SettingsDep
from app.schemas.dashboard import Analytics, AppSettingsOut, DashboardStats

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/stats", response_model=DashboardStats)
def stats(service: Dashboard) -> DashboardStats:
    return service.stats()


@router.get("/dashboard/analytics", response_model=Analytics)
def analytics(service: Dashboard, days: Annotated[int, Query(ge=7, le=180)] = 30) -> Analytics:
    return service.analytics(days)


@router.get("/settings", response_model=AppSettingsOut)
def app_settings(request: Request, settings: SettingsDep, now: Now) -> AppSettingsOut:
    """Read-only, non-secret configuration. API keys are reported only as configured or not."""
    return AppSettingsOut(
        app_env=settings.app_env,
        as_of=now,
        clock_pinned=settings.as_of_date is not None,
        delayed_threshold_days=settings.delayed_threshold_days,
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        api_key_configured=settings.api_key_configured,
        retrieval_top_k=settings.retrieval_top_k,
        retrieval_min_score=settings.retrieval_min_score,
        cache_enabled=settings.cache_enabled,
        kb_entries=len(request.app.state.brew_buddy.retriever.entries),
        eval_api_enabled=settings.enable_eval_api and settings.app_env != "production",
    )
