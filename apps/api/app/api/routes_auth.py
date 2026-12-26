"""/api/auth/*, /api/me and /api/org."""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError

from app.api.deps import Auth, CurrentOrg, DbSession, Owner
from app.api.models_core import LoginBody, MeOut, OkOut, OrgOut, OrgPatch, SignupBody
from app.core.config import get_settings
from app.db.models import Organisation, User
from app.security.auth import (
    clear_session_cookie,
    create_session_token,
    hash_password,
    set_session_cookie,
    verify_password,
)
from app.security.ratelimit import rate_limit
from app.services.orgs import (
    EmailTaken,
    audit,
    create_org,
    create_user,
    find_user_by_email,
    me_to_api,
    org_to_api,
)

router = APIRouter(prefix="/api", tags=["auth"])
BAD_LOGIN = "That email and password don't match. Please try again."


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """Verified against when the email is unknown, so timing does not reveal which emails exist."""
    return hash_password(secrets.token_hex(16))


def _login_response(response: Response, user: User, org: Organisation) -> dict[str, Any]:
    set_session_cookie(response, create_session_token(user.id, org.id, user.role))
    return me_to_api(user, org)


@router.post("/auth/signup", response_model=MeOut, dependencies=[Depends(rate_limit("signup"))])
def signup(body: SignupBody, response: Response, db: DbSession) -> dict[str, Any]:
    for _ in range(3):
        try:
            org = create_org(db, name=body.org_name, org_type=body.org_type.value)
            user = create_user(db, org, str(body.email), body.password, role="owner")
            audit(db, "signup", org_id=org.id, user_id=user.id, target_type="org", target_id=org.id)
            db.commit()
            return _login_response(response, user, org)
        except EmailTaken:
            db.rollback()
            raise HTTPException(status_code=409, detail="An account with this email already exists. Please sign in.") from None
        except IntegrityError:  # slug race with a concurrent signup: retry with a new slug
            db.rollback()
    raise HTTPException(status_code=409, detail="Please try again with a slightly different organisation name.")


@router.post("/auth/login", response_model=MeOut, dependencies=[Depends(rate_limit("login"))])
def login(body: LoginBody, response: Response, db: DbSession) -> dict[str, Any]:
    user = find_user_by_email(db, body.email)
    if user is None:
        verify_password(_dummy_hash(), body.password)
        raise HTTPException(status_code=401, detail=BAD_LOGIN)
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(status_code=401, detail=BAD_LOGIN)
    org = db.get(Organisation, user.org_id)
    if org is None:
        raise HTTPException(status_code=401, detail=BAD_LOGIN)
    audit(db, "login", org_id=org.id, user_id=user.id)
    db.commit()
    return _login_response(response, user, org)


@router.post("/auth/demo", response_model=MeOut, dependencies=[Depends(rate_limit("login"))])
def demo_login(response: Response, db: DbSession) -> dict[str, Any]:
    s = get_settings()
    if not s.demo_mode:
        raise HTTPException(status_code=404, detail="The demo login is turned off.")
    from app.services.warmup import wait_until_ready

    if not wait_until_ready(timeout=90):  # the demo is still seeding right after a cold start
        raise HTTPException(status_code=503,
                            detail="The sample organisation is still being prepared. Please try again in a minute.")
    db.expire_all()
    user = find_user_by_email(db, s.demo_email)
    org = db.get(Organisation, user.org_id) if user else None
    if user is None or org is None or not org.is_sample:
        raise HTTPException(status_code=404, detail="The demo organisation isn't set up yet. Run the seed command first.")
    return _login_response(response, user, org)


@router.post("/auth/logout", response_model=OkOut)
def logout(response: Response) -> dict[str, bool]:
    clear_session_cookie(response)
    return {"ok": True}


@router.get("/me", response_model=MeOut)
def me(auth: Auth, db: DbSession) -> dict[str, Any]:
    user = db.get(User, auth.user_id)
    org = db.get(Organisation, auth.org_id)
    if user is None or org is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return me_to_api(user, org)


@router.patch("/org", response_model=OrgOut)
def patch_org(body: OrgPatch, auth: Owner, org: CurrentOrg,
              db: DbSession) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if value is None:
            continue
        if key == "org_type":
            value = value.value if hasattr(value, "value") else value
        elif isinstance(value, str):
            value = value.strip()
        setattr(org, key, value)
    audit(db, "org_updated", org_id=org.id, user_id=auth.user_id, target_type="org", target_id=org.id)
    db.commit()
    return org_to_api(org)
