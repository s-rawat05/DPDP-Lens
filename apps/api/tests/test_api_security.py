"""SSRF, uploads, CSRF, rate limiting, security headers, size limits and error shapes."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.db


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://169.254.169.254/latest/meta-data/",
                                 "http://localhost:8080/admin", "file:///etc/passwd", "http://10.0.0.5/"])
@pytest.mark.parametrize("source_type", ["website", "google_form"])
def test_ssrf_urls_rejected(signup, url: str, source_type: str) -> None:
    pytest.importorskip("app.security.ssrf")
    c = signup("SSRF Org")
    r = c.post("/api/scans", json={"source_type": source_type, "url": url})
    assert r.status_code == 400, r.text
    assert isinstance(r.json()["detail"], str) and r.json()["detail"]
    assert c.get("/api/scans").json() == []


def test_non_google_link_rejected_for_google_form(signup) -> None:
    pytest.importorskip("app.parsers.google_form")
    c = signup("Link Org")
    r = c.post("/api/scans", json={"source_type": "google_form", "url": "https://example.com/form"})
    assert r.status_code == 400 and "Google Form" in r.json()["detail"]


def test_upload_rejected_by_magic_bytes(signup) -> None:
    pytest.importorskip("app.security.uploads")
    c = signup("Upload Org")
    r = c.post("/api/scans", data={"source_type": "paper"},
               files={"file": ("form.jpg", b"#!/bin/sh\necho not an image\n", "image/jpeg")})
    assert r.status_code == 400, r.text
    assert c.get("/api/scans").json() == []
    r = c.post("/api/scans", files={"source_type": (None, "paper")})  # multipart without a file part
    assert r.status_code == 400 and "photo or PDF" in r.json()["detail"]
    r = c.post("/api/scans", data={"source_type": "paper"})  # urlencoded: refused by the CSRF guard
    assert r.status_code == 415


def test_upload_too_large(signup, app) -> None:
    c = signup("Big Upload Org")
    limit = app.state.settings.upload_max_bytes
    r = c.post("/api/scans", data={"source_type": "paper"},
               files={"file": ("big.png", b"\x89PNG" + b"0" * (limit + 128 * 1024), "image/png")})
    assert r.status_code == 413 and r.json()["detail"] == "That upload is too large."


def test_csrf_content_type_and_origin(signup) -> None:
    c = signup("CSRF Org")
    r = c.post("/api/auth/logout", content=b"x=1", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415 and r.json() == {"detail": "Please send this request as JSON."}
    r = c.patch("/api/org", json={"name": "Evil"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = c.patch("/api/org", json={"dpo_name": "Ok"}, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    r = c.patch("/api/org", json={"dpo_name": "Ok"}, headers={"Origin": "http://testserver"})
    assert r.status_code == 200


def test_cors_allows_only_web_origin(client) -> None:
    ok = client.options("/api/me", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert ok.headers.get("access-control-allow-credentials") == "true"
    bad = client.options("/api/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_security_headers(client) -> None:
    r = client.get("/api/system")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    csp = r.headers["content-security-policy"]
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "data:" in csp


def test_rate_limit_login(app, client) -> None:
    from app.security.ratelimit import RateLimiter

    original = app.state.rate_limiter
    app.state.rate_limiter = RateLimiter(3)
    try:
        codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope-nope"}).status_code
                 for _ in range(5)]
        assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]
        r = client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope-nope"})
        assert "wait a minute" in r.json()["detail"]
        # other routes have their own bucket
        assert client.post("/api/auth/signup", json={"email": "bad"}).status_code == 422
    finally:
        app.state.rate_limiter = original


def test_rate_limit_public_posts(app, client) -> None:
    from app.security.ratelimit import RateLimiter

    original = app.state.rate_limiter
    app.state.rate_limiter = RateLimiter(2)
    try:
        url = "/p/no-such-org/n/00000000-0000-0000-0000-000000000000/consent"
        codes = [client.post(url, json={"email": "a@example.com"}).status_code for _ in range(3)]
        assert codes == [404, 404, 429]
    finally:
        app.state.rate_limiter = original


def test_errors_are_plain_json(app, signup, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app.services import dashboard as dash

    c = signup("Error Org")
    assert c.get("/api/nope").json() == {"detail": "We couldn't find that."}

    def boom(*_a, **_k):
        raise RuntimeError("secret-internal-detail asha@example.com")

    monkeypatch.setattr("app.api.routes_system.dashboard", boom)
    with TestClient(app, raise_server_exceptions=False) as raw:
        raw.cookies.update(c.cookies)
        r = raw.get("/api/dashboard")
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong on our side. Please try again."}
    assert dash.dashboard is not boom


def test_internal_token_scopes(client, signup) -> None:
    internal = {"X-Internal-Token": "test-internal-token"}
    assert client.post("/api/reminders/run", headers=internal).status_code == 200
    assert client.post("/api/monitors/run", headers=internal).status_code == 200
    # A wrong token does not bypass the CSRF content-type rule, and is refused by the route itself.
    assert client.post("/api/reminders/run", headers={"X-Internal-Token": "guess"}).status_code == 415
    assert client.post("/api/reminders/run", json={}, headers={"X-Internal-Token": "guess"}).status_code == 401


def test_queue_unavailable_is_friendly(signup, monkeypatch) -> None:
    from app.jobs import queue

    def down(*_a, **_k):
        raise queue.QueueUnavailable()

    monkeypatch.setattr("app.api.routes_scans.enqueue_scan", down)
    c = signup("Queue Org")
    r = c.post("/api/scans", json={"source_type": "google_form",
                                   "url": "https://docs.google.com/forms/d/e/1FAIpQLSdpdpLensQueueTest/viewform"})
    assert r.status_code == 503 and "background worker" in r.json()["detail"]
    scans = c.get("/api/scans").json()
    assert len(scans) == 1 and scans[0]["status"] == "error"
