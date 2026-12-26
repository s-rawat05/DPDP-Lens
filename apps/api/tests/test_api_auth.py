"""Auth, session cookie, /api/me and /api/org (needs TEST_DATABASE_URL)."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.db


def _email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.com"


def test_signup_login_logout_me(client) -> None:
    email = _email()
    r = client.post("/api/auth/signup", json={"email": email, "password": "correct-horse-battery",
                                              "org_name": "Hill Coaching Centre", "org_type": "coaching_centre"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["user"]["email"] == email and me["user"]["role"] == "owner"
    assert set(me["org"]) == {"id", "name", "slug", "org_type", "contact_name", "contact_email", "contact_phone",
                              "dpo_name", "default_retention_days", "request_response_days",
                              "purge_after_days", "is_sample"}
    assert me["org"]["slug"].startswith("hill-coaching-centre")
    assert me["org"]["request_response_days"] == 90 and me["org"]["is_sample"] is False
    cookie = r.headers["set-cookie"].lower()
    assert "dpdp_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie

    assert client.get("/api/me").json()["user"]["email"] == email
    assert client.post("/api/auth/logout", json={}).json() == {"ok": True}
    r = client.get("/api/me")
    assert r.status_code == 401 and r.json() == {"detail": "Please sign in to continue."}

    r = client.post("/api/auth/login", json={"email": email.upper(), "password": "correct-horse-battery"})
    assert r.status_code == 200 and r.json()["user"]["email"] == email
    assert client.get("/api/me").status_code == 200


def test_login_failures_are_friendly(client) -> None:
    r = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "whatever-123"})
    assert r.status_code == 401
    assert r.json()["detail"].startswith("That email and password don't match")


def test_duplicate_signup_and_validation(client) -> None:
    email = _email()
    body = {"email": email, "password": "long-enough-pw", "org_name": "Org One", "org_type": "ngo"}
    assert client.post("/api/auth/signup", json=body).status_code == 200
    r = client.post("/api/auth/signup", json={**body, "org_name": "Org Two"})
    assert r.status_code == 409 and "already exists" in r.json()["detail"]
    r = client.post("/api/auth/signup", json={**body, "email": "not-an-email", "password": "short"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str) and "email" in r.json()["detail"]


def test_tampered_cookie_is_rejected(client) -> None:
    client.cookies.set("dpdp_session", "not-a-jwt")
    assert client.get("/api/me").status_code == 401


def test_patch_org_owner_only(signup, app) -> None:
    owner = signup("Bhimtal Clinic", "clinical_establishment")
    r = owner.patch("/api/org", json={"contact_name": "Front Desk", "contact_email": "desk@example.org",
                                      "request_response_days": 30, "dpo_name": "Dr A"})
    assert r.status_code == 200, r.text
    org = r.json()
    assert org["contact_name"] == "Front Desk" and org["request_response_days"] == 30
    assert org["org_type"] == "clinical_establishment"
    r = owner.patch("/api/org", json={"contact_email": "nope"})
    assert r.status_code == 422

    from app.db.models import Organisation, User
    from app.db.session import session_scope
    from app.services.orgs import create_user

    member_email = _email()
    with session_scope() as s:
        org_row = s.get(Organisation, uuid.UUID(org["id"]))
        create_user(s, org_row, member_email, "member-password", role="member")
    from fastapi.testclient import TestClient

    with TestClient(app) as member:
        assert member.post("/api/auth/login", json={"email": member_email, "password": "member-password"}).status_code == 200
        r = member.patch("/api/org", json={"name": "Hijacked"})
        assert r.status_code == 403 and "owner" in r.json()["detail"]
        assert member.get("/api/me").json()["user"]["role"] == "member"
    with session_scope() as s:
        assert s.query(User).filter(User.email == member_email).one().role == "member"


def test_system_and_health_need_no_auth(client) -> None:
    r = client.get("/api/system")
    assert r.status_code == 200
    info = r.json()
    assert info["duties_effective_date"] == "2027-05-13"
    assert info["llm_provider"] == "none" and info["llm_model"] is None
    assert info["n8n_enabled"] is False and info["email_mode"] == "outbox"
    h = client.get("/api/health").json()
    assert h == {"status": "ok", "db": True, "redis": None, "warming_up": False}


def test_dashboard_for_new_org(signup) -> None:
    c = signup("Empty Org")
    d = c.get("/api/dashboard").json()
    assert d["last_scan"] is None and d["reports_count"] == 0 and d["open_requests"] == 0
    from datetime import date, datetime
    from zoneinfo import ZoneInfo

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    assert d["days_until_duties"] == (date(2027, 5, 13) - today).days
