"""FastAPI app factory: routers, middleware, startup (migrations, optional scheduler), SPA serving.

Run: uvicorn app.main:app --port 8080   (behind a proxy add --proxy-headers)
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_auth,
    routes_ledger,
    routes_public,
    routes_reports,
    routes_rules,
    routes_scans,
    routes_system,
)
from app.api.errors import install_error_handlers
from app.api.middleware import BodySizeLimitMiddleware, CSRFMiddleware, SecurityHeadersMiddleware
from app.api.spa import mount_spa
from app.core.config import Settings, get_settings
from app.security.ratelimit import build_limiter

log = logging.getLogger("app")


def _truthy(value: str | None, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _startup_migrate(settings: Settings) -> None:
    if settings.app_env == "test" or not _truthy(os.environ.get("AUTO_MIGRATE"), True):
        return
    from app.db.migrate import apply_migrations

    try:
        applied = apply_migrations()
        if applied:
            log.info("Applied migrations: %s", ", ".join(applied))
    except Exception as exc:  # noqa: BLE001 - start anyway; /api/health reports db=false
        log.error("Database migration failed at startup (%s)", type(exc).__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await asyncio.to_thread(_startup_migrate, settings)
        if _truthy(os.environ.get("WARMUP_ON_STARTUP"), False):
            # Single-container demo: index clauses / seed the sample org without holding the port shut.
            from app.services.warmup import start_warmup

            start_warmup(seed_demo=_truthy(os.environ.get("SEED_DEMO"), True))
        task = None
        if settings.internal_scheduler:
            from app.jobs.scheduler import start_scheduler

            task = start_scheduler()
        try:
            yield
        finally:
            if task is not None:
                task.cancel()

    dev_docs = settings.app_env != "prod"
    app = FastAPI(
        title="DPDP Lens API",
        version=routes_system.VERSION,
        lifespan=lifespan,
        docs_url="/api/docs" if dev_docs else None,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect" if dev_docs else None,
        openapi_url="/api/openapi.json" if dev_docs else None,
    )
    app.state.settings = settings
    app.state.rate_limiter = build_limiter()
    install_error_handlers(app)

    for module in (routes_system, routes_auth, routes_scans, routes_reports, routes_ledger, routes_rules,
                   routes_public):
        app.include_router(module.router)

    # Middleware: the last added runs first. Order (outermost first): security headers, CORS,
    # body-size limit, CSRF.
    app.add_middleware(CSRFMiddleware, settings=settings)
    app.add_middleware(BodySizeLimitMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.web_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-Requested-With"],
        max_age=600,
    )
    app.add_middleware(SecurityHeadersMiddleware)

    if settings.serve_web:
        mount_spa(app, settings.web_dist_dir)
    return app


app = create_app()
