"""Tenant isolation: organisation B gets 404 (never 403) for every one of organisation A's ids."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.db


def test_org_b_cannot_see_or_change_org_a(signup, golden_flow, client_factory) -> None:
    a = signup("Org A College", "educational_institution")
    ids = golden_flow(a)
    slug_a = a.get("/api/me").json()["org"]["slug"]
    req = client_factory().post(f"/p/{slug_a}/n/{ids['notice_id']}/request",
                                json={"type": "access", "contact": "student@example.com", "details": ""})
    assert req.status_code == 200
    request_id = a.get("/api/requests").json()[0]["id"]
    form_id = a.get(f"/api/scans/{ids['scan_id']}").json()["form_id"]

    b = signup("Org B Coaching", "coaching_centre")
    sid, rid, fid, nid = ids["scan_id"], ids["report_id"], ids["fix_id"], ids["notice_id"]
    attempts = [
        ("GET", f"/api/scans/{sid}", None),
        ("GET", f"/api/scans/{sid}/events", None),
        ("PATCH", f"/api/scans/{sid}", {"purpose": "other"}),
        ("PATCH", f"/api/scans/{sid}/fields/f1", {"data_type": "email"}),
        ("POST", f"/api/scans/{sid}/check", {}),
        ("POST", f"/api/scans/{sid}/rescan", {}),
        ("GET", f"/api/reports/{rid}", None),
        ("POST", f"/api/reports/{rid}/fix", {}),
        ("GET", f"/api/fixes/{fid}", None),
        ("GET", f"/api/fixes/{fid}/notice?format=txt", None),
        ("GET", f"/api/fixes/{fid}/export.json", None),
        ("POST", f"/api/notices/{nid}/publish", {}),
        ("PATCH", f"/api/requests/{request_id}", {"status": "closed"}),
        ("POST", f"/api/forms/{form_id}/monitor", {"enabled": True}),
    ]
    for method, url, body in attempts:
        r = b.request(method, url, json=body)
        assert r.status_code == 404, (method, url, r.status_code, r.text)
        assert r.json()["detail"].startswith("We couldn't find that"), (url, r.json())

    assert b.get("/api/scans").json() == []
    assert b.get("/api/reports").json() == []
    assert b.get("/api/notices").json() == []
    assert b.get("/api/consents").json() == []
    assert b.get("/api/requests").json() == []
    assert b.get("/api/outbox").json() == []
    assert b.get("/api/dashboard").json()["last_scan"] is None
    assert b.post("/api/reminders/run", json={}).json() == {"sent": 0}
    assert b.post("/api/monitors/run", json={}).json() == {"checked": 0, "changed": []}

    # A still owns everything and nothing was changed by B's attempts.
    assert a.get("/api/requests").json()[0]["status"] == "open"
    assert a.get(f"/api/scans/{sid}").json()["status"] == "fixed"
    # A random / malformed id is also a plain 404.
    assert b.get(f"/api/scans/{uuid.uuid4()}").status_code == 404
    assert b.get("/api/scans/not-a-uuid").status_code == 404


def test_signed_out_is_401_everywhere(client) -> None:
    for method, url in [("GET", "/api/scans"), ("GET", "/api/dashboard"), ("GET", "/api/requests"),
                        ("GET", "/api/rules"), ("POST", "/api/ask"), ("POST", "/api/reminders/run"),
                        ("GET", "/api/outbox"), ("PATCH", "/api/org")]:
        r = client.request(method, url, json={} if method != "GET" else None)
        assert r.status_code == 401, (url, r.status_code)
        assert r.json() == {"detail": "Please sign in to continue."}
