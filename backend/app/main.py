import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.routing import Match

from app.api.routes import brew_buddy, dashboard, evaluation, health, orders, tickets
from app.core.config import Settings, get_settings
from app.core.errors import NotFoundError, register_exception_handlers
from app.core.logging import configure_logging
from app.core.metrics import RequestMetrics
from app.core.rate_limit import SlidingWindowLimiter
from app.core.shared import SharedAnswerCache, SharedAssistantStats, SharedLimiter, SharedMetrics
from app.db import migrations
from app.db.init_db import SHIPMENT_EVENTS_FILE, import_shipment_events, is_empty, seed_from_csv
from app.db.session import build_engine, build_session_factory
from app.services.ai.assistant import BrewBuddy
from app.services.ai.factory import build_brew_buddy
from app.utils.clock import Clock, fixed_clock, system_clock

logger = logging.getLogger("app")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


class UnsafeConfigurationError(RuntimeError):
    pass


def _route_template(request: Request) -> str:
    """The matched route pattern (/api/orders/{order_id}), never the raw path or query."""
    for route in request.app.router.routes:
        match, _ = route.matches(request.scope)
        if match is Match.FULL:
            return getattr(route, "path", "unmatched")
    return "unmatched"


def _prepare_demo_database(settings: Settings, engine, session_factory) -> None:  # type: ignore[no-untyped-def]
    if settings.auto_migrate:
        state = migrations.migration_state(engine)
        path = migrations.sqlite_path(settings.database_url)
        if state["status"] in ("behind", "legacy_unversioned") and path and path.exists():
            backup = migrations.backup_sqlite(settings.database_url)
            logger.info("pre_migration_backup", extra={"backup": backup.name})
        migrations.upgrade(engine)
    if not settings.auto_seed:
        return
    if not (settings.data_dir / "orders.csv").exists():
        logger.warning("auto_seed_skipped_no_csv", extra={"data_dir": str(settings.data_dir)})
    elif is_empty(session_factory):
        seed_from_csv(session_factory, settings.data_dir)
    elif (settings.data_dir / SHIPMENT_EVENTS_FILE).exists():
        # An existing demo database from before shipped_at: fill dispatch dates once.
        try:
            import_shipment_events(session_factory, settings.data_dir / SHIPMENT_EVENTS_FILE)
        except ValueError:
            logger.warning("shipment_events_not_applied_data_mismatch")


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    assistant: BrewBuddy | None = None,
) -> FastAPI:
    cfg: Settings = settings or get_settings()
    configure_logging(cfg.log_level)
    if cfg.is_production and (problems := cfg.production_problems()):
        raise UnsafeConfigurationError("Refusing to start in production: " + "; ".join(problems))
    settings = cfg

    engine = build_engine(cfg.database_url)
    session_factory = build_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        _prepare_demo_database(cfg, engine, session_factory)
        logger.info(
            "startup",
            extra={
                "env": cfg.app_env,
                "llm_provider": cfg.llm_provider,
                "auth_mode": cfg.auth_mode,
                "schema": migrations.migration_state(engine)["status"],
            },
        )
        yield
        app.state.brew_buddy.provider.close()
        engine.dispose()

    app = FastAPI(
        title="Daily Brew Support API",
        version="1.1.0",
        description="Order tracking for the support team and the Brew Buddy AI assistant.",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.clock = clock or (
        fixed_clock(settings.as_of_date) if settings.as_of_date else system_clock
    )
    app.state.brew_buddy = assistant or build_brew_buddy(settings, engine=engine)
    app.state.metrics = RequestMetrics()
    app.state.chat_limiter = SlidingWindowLimiter(settings.chat_rate_limit_per_minute)

    shared = engine.dialect.name == "postgresql"
    if shared:
        app.state.chat_limiter = SharedLimiter(engine, settings.chat_rate_limit_per_minute)
        app.state.metrics = SharedMetrics(engine)
        app.state.brew_buddy.stats = SharedAssistantStats(engine)
        if settings.cache_enabled:
            app.state.brew_buddy.cache = SharedAnswerCache(engine, settings.cache_max_entries)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def access_log(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - started) * 1000
        route = _route_template(request)
        if shared:
            if route not in ("/api/health/live", "/api/health/ready"):
                await run_in_threadpool(
                    app.state.metrics.observe, route, response.status_code, duration_ms
                )
        else:
            app.state.metrics.observe(route, response.status_code, duration_ms)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        # Route template only: raw paths and query strings carry phone numbers and order IDs.
        logger.info(
            "request",
            extra={
                "method": request.method,
                "route": route,
                "status": response.status_code,
                "duration_ms": round(duration_ms, 1),
            },
        )
        return response

    register_exception_handlers(app)
    for module in (health, dashboard, orders, tickets, brew_buddy, evaluation):
        app.include_router(module.router, prefix="/api")
    app.include_router(brew_buddy.public_router, prefix="/api")
    _mount_frontend(app, settings.frontend_dist_dir)
    return app


def _mount_frontend(app: FastAPI, dist: Path | None) -> None:
    """Serve the built React app from the API process (one origin, no CORS in production)."""
    if dist is None:
        return
    index = dist / "index.html"
    if not index.exists():
        raise UnsafeConfigurationError(f"FRONTEND_DIST_DIR has no index.html: {dist}")
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise NotFoundError("Not found")
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        # Client-side routes (/orders, /tickets/T501...) get the app shell; never cached so a
        # deploy is picked up on the next navigation.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
