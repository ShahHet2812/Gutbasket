from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import AdminStaff, Assistant, CurrentStaff, DbSession, Now, SettingsDep
from app.db.migrations import migration_state

router = APIRouter(tags=["general"])


@router.get("/health/live")
def live() -> dict[str, str]:
    """Liveness: the process is up and serving. No dependencies are checked."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready(request: Request, db: DbSession, assistant: Assistant) -> JSONResponse:
    """Readiness: the database answers and its schema is at the expected migration.
    A degraded LLM provider is reported but does not fail readiness: fallbacks still answer."""
    checks: dict[str, Any] = {}
    ok = True
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - report, do not leak the error text
        checks["database"] = "unavailable"
        ok = False
    if ok:
        state = migration_state(request.app.state.engine)
        checks["schema"] = state
        ok = state["status"] == "current"
    checks["llm_provider"] = assistant.provider_status
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ok" if ok else "not_ready", "checks": checks},
    )


@router.get("/health")
def health(db: DbSession, settings: SettingsDep, now: Now, _: CurrentStaff) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "env": settings.app_env, "database": "ok", "as_of": now}


@router.get("/me")
def me(staff: CurrentStaff, settings: SettingsDep) -> dict[str, Any]:
    return {
        "email": staff.email,
        "roles": sorted(staff.roles),
        "demo": staff.demo,
        "logout_url": settings.auth_logout_url,
    }


@router.get("/metrics")
def metrics(request: Request, assistant: Assistant, _: AdminStaff) -> dict[str, Any]:
    """Request counts/latency by route template, plus Brew Buddy routing and spend counters."""
    return {
        "requests": request.app.state.metrics.snapshot(),
        "brew_buddy": {
            **assistant.stats.snapshot(),
            "provider_status": assistant.provider_status,
            "spent_today_inr": assistant.spend_guard.spent_today_inr
            if assistant.spend_guard
            else 0.0,
            "cache": (
                {
                    "hits": assistant.cache.hits,
                    "misses": assistant.cache.misses,
                    "size": len(assistant.cache),
                }
                if assistant.cache
                else None
            ),
        },
    }
