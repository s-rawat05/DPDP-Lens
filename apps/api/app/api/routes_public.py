"""Public notice pages: /p/{org_slug}/n/{notice_id} (no sign-in, rate-limited POSTs).

GET returns PublicNotice JSON when the client asks for application/json; browsers get the SPA
(index.html when SERVE_WEB=true, otherwise a redirect to the web app's origin)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from app.api.deps import DbSession
from app.api.models_core import PublicActionResult, PublicEmailBody, PublicNotice, PublicRequestBody
from app.core.config import get_settings
from app.security.ratelimit import rate_limit
from app.services.public import give_consent, make_request, public_notice, published_notice

router = APIRouter(prefix="/p", tags=["public"])


def wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


@router.get("/{org_slug}/n/{notice_id}", response_model=PublicNotice)
def get_public_notice(org_slug: str, notice_id: str, request: Request, db: DbSession) -> Any:
    if not wants_json(request):
        return spa_response(request)
    org, notice = published_notice(db, org_slug, notice_id)
    return public_notice(org, notice)


def spa_response(request: Request) -> Response:
    s = get_settings()
    index = s.web_dist_dir / "index.html"
    if s.serve_web and index.is_file():
        return FileResponse(index, media_type="text/html")
    origin = (s.web_origins or [s.public_base_url])[0].rstrip("/")
    path = request.url.path
    if request.url.query:
        path += f"?{request.url.query}"
    return RedirectResponse(origin + path, status_code=307)


@router.post("/{org_slug}/n/{notice_id}/consent", response_model=PublicActionResult,
             response_model_exclude_none=True, dependencies=[Depends(rate_limit("public-consent"))])
def consent(org_slug: str, notice_id: str, body: PublicEmailBody, db: DbSession) -> dict[str, Any]:
    org, notice = published_notice(db, org_slug, notice_id)
    return give_consent(db, org, notice, str(body.email), "given")


@router.post("/{org_slug}/n/{notice_id}/withdraw", response_model=PublicActionResult,
             response_model_exclude_none=True, dependencies=[Depends(rate_limit("public-withdraw"))])
def withdraw(org_slug: str, notice_id: str, body: PublicEmailBody, db: DbSession) -> dict[str, Any]:
    org, notice = published_notice(db, org_slug, notice_id)
    return give_consent(db, org, notice, str(body.email), "withdrawn")


@router.post("/{org_slug}/n/{notice_id}/request", response_model=PublicActionResult,
             response_model_exclude_none=True, dependencies=[Depends(rate_limit("public-request"))])
def rights_request(org_slug: str, notice_id: str, body: PublicRequestBody,
                   db: DbSession) -> dict[str, Any]:
    org, notice = published_notice(db, org_slug, notice_id)
    return make_request(db, org, notice, req_type=body.type, contact=body.contact, details=body.details)


