"""Website scans: the parent goes to `crawled` with site info; one child scan per form found
(crawler monkeypatched; no browser or network)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.db


def _site(url: str) -> SimpleNamespace:
    from app.schemas.form import FormField, FormLink, InputType, NormalisedForm, SourceType

    contact = NormalisedForm(source_type=SourceType.website, source_url="https://college.example.org/contact",
                             title="Contact us", fields=[
                                 FormField(field_id="w1", position=0, label="Your name"),
                                 FormField(field_id="w2", position=1, label="Email", input_type=InputType.email),
                                 FormField(field_id="w3", position=2, label="Message", input_type=InputType.long_text),
                             ]).with_hash()
    admission = NormalisedForm(source_type=SourceType.website, source_url="https://college.example.org/apply",
                               title="Admission enquiry", fields=[
                                   FormField(field_id="w1", position=0, label="Student name"),
                                   FormField(field_id="w2", position=1, label="Date of birth", input_type=InputType.date),
                               ]).with_hash()
    return SimpleNamespace(forms=[contact, admission], pages_visited=4,
                           privacy_links=[FormLink(text="Privacy policy", href="https://college.example.org/privacy")],
                           skipped=["https://college.example.org/login (robots.txt)"])


def test_website_scan_creates_children(signup, monkeypatch, sse) -> None:
    pytest.importorskip("app.classify.service")
    pytest.importorskip("app.security.ssrf")
    from app.services import external

    monkeypatch.setattr(external, "crawl_site", _site)
    c = signup("Website College", "educational_institution")
    r = c.post("/api/scans", json={"source_type": "website", "url": "https://college.example.org/"})
    assert r.status_code == 202, r.text
    parent_id = r.json()["scan_id"]
    events = sse(c, parent_id)
    assert events[-1] == ("status", {"status": "crawled"})
    assert any(d.get("message") == "Visited 4 pages and found 2 forms" for e, d in events if e == "step")
    parent = c.get(f"/api/scans/{parent_id}").json()
    assert parent["status"] == "crawled" and parent["form_id"] is None and parent["fields"] == []
    assert parent["site"]["pages_visited"] == 4 and parent["site"]["privacy_links"][0]["text"] == "Privacy policy"
    assert [k["title"] for k in parent["children"]] == ["Contact us", "Admission enquiry"]
    assert all(k["status"] == "awaiting_review" and k["parent_scan_id"] == parent_id for k in parent["children"])
    listed = c.get("/api/scans").json()
    assert [s["id"] for s in listed] == [parent_id]  # top-level scans only
    child = c.get(f"/api/scans/{parent['children'][1]['id']}").json()
    assert child["source_url"] == "https://college.example.org/apply" and len(child["fields"]) == 2
    assert c.post(f"/api/scans/{parent_id}/check", json={}).status_code == 400
    assert child["purpose"] is None and child["suggested_purpose"] == "admission_application"
    r = c.post(f"/api/scans/{child['id']}/check", json={})
    assert r.status_code == 200, r.text
    checked = c.get(f"/api/scans/{child['id']}").json()
    assert checked["status"] == "checked" and checked["purpose"] == "admission_application"


def test_parser_error_becomes_friendly_scan_error(signup, monkeypatch, sse) -> None:
    errors = pytest.importorskip("app.parsers.errors")
    pytest.importorskip("app.security.ssrf")
    from app.services import external

    def needs_sign_in(url: str):
        raise errors.FormNeedsSignIn()

    monkeypatch.setattr(external, "fetch_google_form", needs_sign_in)
    c = signup("Sign-in Org")
    r = c.post("/api/scans", json={"source_type": "google_form",
                                   "url": "https://docs.google.com/forms/d/e/1FAIpQLSprivate/viewform"})
    scan_id = r.json()["scan_id"]
    events = sse(c, scan_id)
    assert events[-1] == ("status", {"status": "error"})
    detail = c.get(f"/api/scans/{scan_id}").json()
    assert detail["status"] == "error" and detail["error"] == errors.FormNeedsSignIn().user_message
    assert "Traceback" not in detail["error"]
    assert c.patch(f"/api/scans/{scan_id}", json={"purpose": "other"}).status_code == 409
