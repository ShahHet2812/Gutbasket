import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import brew_buddy, dashboard, evaluation, health, orders, tickets
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db.init_db import create_schema, is_empty, seed_from_csv
from app.db.session import build_engine, build_session_factory
from app.services.ai.assistant import BrewBuddy
from app.services.ai.factory import build_brew_buddy
from app.utils.clock import Clock, fixed_clock, system_clock

logger = logging.getLogger("app")


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    assistant: BrewBuddy | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        create_schema(engine)
        if settings.auto_seed and is_empty(session_factory):
            if (settings.data_dir / "orders.csv").exists():
                seed_from_csv(session_factory, settings.data_dir)
            else:
                logger.warning(
                    "auto_seed_skipped_no_csv", extra={"data_dir": str(settings.data_dir)}
                )
        logger.info(
            "startup",
            extra={"env": settings.app_env, "llm_provider": settings.llm_provider},
        )
        yield
        engine.dispose()

    app = FastAPI(
        title="Daily Brew Support API",
        version="1.0.0",
        description="Order tracking for the support team and the Brew Buddy AI assistant.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.clock = clock or (
        fixed_clock(settings.as_of_date) if settings.as_of_date else system_clock
    )
    app.state.brew_buddy = assistant or build_brew_buddy(settings)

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
        # Path only: query strings carry customer phone numbers.
        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )
        return response

    register_exception_handlers(app)
    for module in (health, dashboard, orders, tickets, brew_buddy, evaluation):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
