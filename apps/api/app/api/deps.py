"""FastAPI dependencies: DB session, the signed-in user, tenant repository, internal token."""

from __future__ import annotations

import hmac
import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Organisation, User
from app.db.repo import TenantRepo, parse_uuid
from app.db.session import get_db
from app.security.auth import COOKIE_NAME, AuthContext, decode_session_token

SIGN_IN = "Please sign in to continue."
_WEAK_INTERNAL_TOKENS = {"", "change-me-internal"}
DbSession = Annotated[Session, Depends(get_db)]


def get_auth(request: Request, db: DbSession) -> AuthContext:
    token = request.cookies.get(COOKIE_NAME)
    claims = decode_session_token(token) if token else None
    if not claims:
        raise HTTPException(status_code=401, detail=SIGN_IN)
    user_id, org_id = parse_uuid(claims.get("sub")), parse_uuid(claims.get("org"))
    user = db.get(User, user_id) if user_id else None
    if user is None or user.org_id != org_id:
        raise HTTPException(status_code=401, detail=SIGN_IN)
    return AuthContext(user_id=user.id, org_id=user.org_id, role=user.role, email=user.email)


Auth = Annotated[AuthContext, Depends(get_auth)]


def require_owner(auth: Auth) -> AuthContext:
    if not auth.is_owner:
        raise HTTPException(status_code=403, detail="Only the organisation owner can change these settings.")
    return auth


Owner = Annotated[AuthContext, Depends(require_owner)]


def get_repo(auth: Auth, db: DbSession) -> TenantRepo:
    return TenantRepo(db, auth.org_id)


Repo = Annotated[TenantRepo, Depends(get_repo)]


def get_org(repo: Repo) -> Organisation:
    org = repo.session.get(Organisation, repo.org_id)
    if org is None:
        raise HTTPException(status_code=401, detail=SIGN_IN)
    return org


CurrentOrg = Annotated[Organisation, Depends(get_org)]


def internal_token_ok(request: Request) -> bool:
    """True when X-Internal-Token matches INTERNAL_API_TOKEN (weak defaults refused in prod)."""
    sent = request.headers.get("x-internal-token")
    if not sent:
        return False
    s = get_settings()
    expected = s.internal_api_token
    if not expected or (s.app_env == "prod" and expected in _WEAK_INTERNAL_TOKENS):
        return False
    return hmac.compare_digest(sent.encode(), expected.encode())


@dataclass(frozen=True)
class Scope:
    """Who is calling an internal endpoint: one org (cookie) or every org (internal token)."""

    org_id: uuid.UUID | None

    @property
    def all_orgs(self) -> bool:
        return self.org_id is None


def get_scope(request: Request, db: DbSession) -> Scope:
    if internal_token_ok(request):
        return Scope(org_id=None)
    auth = get_auth(request, db)
    return Scope(org_id=auth.org_id)


CallerScope = Annotated[Scope, Depends(get_scope)]
