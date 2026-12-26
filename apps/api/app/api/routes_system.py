"""/api/health, /api/system (no auth) and /api/dashboard."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app.api.deps import CurrentOrg, DbSession
from app.api.models_core import DashboardOut, HealthOut, SystemInfo
from app.core.config import get_settings
from app.db.session import db_ok
from app.services.dashboard import dashboard

router = APIRouter(prefix="/api", tags=["system"])
VERSION = "0.1.0"


def _redis_ok() -> bool | None:
    s = get_settings()
    if s.jobs_mode != "rq":
        return None
    try:
        import redis

        return bool(redis.Redis.from_url(s.redis_url, socket_timeout=1, socket_connect_timeout=1).ping())
    except Exception:  # noqa: BLE001 - health check must not raise
        return False


@router.get("/health", response_model=HealthOut)
async def health() -> dict[str, Any]:
    from app.services.warmup import warming_up

    return {"status": "ok", "db": await run_in_threadpool(db_ok), "redis": await run_in_threadpool(_redis_ok),
            "warming_up": warming_up()}


@router.get("/system", response_model=SystemInfo)
def system() -> dict[str, Any]:
    s = get_settings()
    model: str | None = None
    if s.llm_provider == "ollama":
        model = s.ollama_model
    elif s.llm_provider != "none":
        model = s.llm_model
    return {
        "version": VERSION,
        "llm_provider": s.llm_provider,
        "llm_model": model,
        "embed_provider": s.embed_provider,
        "offline_mode": s.offline_mode,
        "ocr_engine": s.ocr_engine,
        "email_mode": s.email_mode,
        "n8n_enabled": bool(s.n8n_webhook_base.strip()),
        "demo_mode": s.demo_mode,
        "duties_effective_date": s.dpdp_duties_effective_date,
    }


@router.get("/dashboard", response_model=DashboardOut)
def get_dashboard(org: CurrentOrg, db: DbSession) -> dict[str, Any]:
    return dashboard(db, org)
