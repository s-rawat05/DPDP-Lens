"""End-to-end Google Form flow through the HTTP API (parser monkeypatched to the golden SAMPLE
fixture; no network): scan -> SSE -> review -> check -> golden report -> fix -> exports -> publish
-> public notice -> consent / withdraw / erasure request -> ledger -> close -> purge -> reminders."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

pytestmark = pytest.mark.db
EXPECTED_FAIL_ROWS = {"f6", "f3", "f4", "group:notice", "group:contact", "group:erasure"}
POINTS = {"must": 15, "should": 8, "advisory": 3}
REPORT_KEYS = {"id", "scan_id", "form_id", "form_title", "source_type", "source_url", "created_at", "purpose",
               "score", "score_label", "breakdown", "findings", "field_rows", "form_groups", "notes", "counts",
               "necessity", "rules_version", "duties_effective_from", "disclaimer", "fix_id", "monitor_enabled",
               "sample"}
DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."


def _rows(report: dict) -> dict[str, list[dict]]:
    rows = {r["field_id"]: r["findings"] for r in report["field_rows"]}
    rows.update({f"group:{g['group']}": g["findings"] for g in report["form_groups"]})
    return rows


def _fails(findings: list[dict]) -> set[str]:
    return {f["rule_id"] for f in findings if f["result"] == "fail"}


def _recompute(report: dict) -> int:
    total, seen = 0, {}
    for f in report["findings"]:
        if f["result"] != "fail":
            continue
        seen[f["rule_id"]] = seen.get(f["rule_id"], 0) + 1
        if f["scope"] == "form" or seen[f["rule_id"]] <= 2:
            total += POINTS[f["level"]]
    return max(0, 100 - total)


@pytest.fixture
def owner(signup):
    c = signup("TechnoFest Committee (test)", "educational_institution")
    r = c.patch("/api/org", json={"contact_name": "Fest Desk", "contact_email": "fest-desk@example.org"})
    assert r.status_code == 200
    return c


def test_scan_events_and_review_detail(owner, golden_flow) -> None:
    ids = golden_flow(owner, publish=False)
    steps = [d for e, d in ids["events"] if e == "step"]
    messages = [s["message"] for s in steps]
    assert "Found 8 fields" in messages
    assert "Labelled 8 fields (offline keyword classifier)" in messages
    assert all(set(s) == {"step", "state", "message", "at"} for s in steps)
    detail = owner.get(f"/api/scans/{ids['scan_id']}").json()
    assert detail["status"] == "fixed" and detail["classifier"] == "keyword"
    assert detail["report_id"] == ids["report_id"] and detail["fix_id"] == ids["fix_id"]
    assert [f["field_id"] for f in detail["fields"]] == [f"f{i}" for i in range(1, 9)]
    f3 = next(f for f in detail["fields"] if f["field_id"] == "f3")
    assert f3["necessity"]["answer"] is True and f3["necessity"]["final_necessity"] == "needed"
    assert f3["purpose_text"] == "" and f3["purpose_stated"] is False
    keys = [q["key"] for q in detail["context_questions"]]
    assert keys == ["audience_may_include_children"]
    assert detail["context_questions"][0]["answer"] is True
    assert {e["step"] for e in detail["events"]} >= {"scan", "classify", "check", "fix"}
    listed = owner.get("/api/scans").json()
    assert listed[0]["id"] == ids["scan_id"] and listed[0]["score"] is not None


def test_report_matches_golden(owner, golden_flow, golden) -> None:
    ids = golden_flow(owner, publish=False)
    r = owner.get(f"/api/reports/{ids['report_id']}")
    assert r.status_code == 200
    report = r.json()
    assert set(report) == REPORT_KEYS
    rows = _rows(report)
    assert {k for k, v in rows.items() if _fails(v)} == EXPECTED_FAIL_ROWS
    for exp in golden["expected_golden_rows"]:
        findings = rows[exp["row"]]
        rule_ids = [exp["rule_id"], *exp.get("also_rule_ids", [])]
        assert set(rule_ids) <= _fails(findings), exp["row"]
        provisions = {ref["provision"] for f in findings if f["rule_id"] in rule_ids for ref in f["refs"]}
        assert set(exp["refs"]) <= provisions, exp["row"]
    assert report["score"] == _recompute(report)
    assert report["counts"]["issues"] == len(EXPECTED_FAIL_ROWS)
    assert report["disclaimer"] == DISCLAIMER and report["purpose"] == "event_registration"
    assert report["fix_id"] == ids["fix_id"] and report["sample"] is False
    summaries = owner.get("/api/reports").json()
    assert summaries[0]["id"] == ids["report_id"] and summaries[0]["issues"] == len(EXPECTED_FAIL_ROWS)


def test_fix_exports_and_publish(owner, golden_flow, client_factory) -> None:
    ids = golden_flow(owner, publish=False)
    fix = ids["fix"]
    assert fix["notice_published"] is False and fix["public_url"] is None
    assert fix["disclaimer"] == DISCLAIMER and fix["notice_en"]["lang"] == "en"
    txt = owner.get(f"/api/fixes/{ids['fix_id']}/notice?lang=en&format=txt")
    assert txt.status_code == 200 and DISCLAIMER in txt.text
    assert "attachment" in txt.headers["content-disposition"]
    html = owner.get(f"/api/fixes/{ids['fix_id']}/notice?lang=hi&format=html")
    assert html.status_code == 200 and html.headers["content-type"].startswith("text/html")
    exported = owner.get(f"/api/fixes/{ids['fix_id']}/export.json").json()
    assert exported["notice_version_hash"] == fix["notice_version_hash"] and exported["disclaimer"] == DISCLAIMER

    pub = owner.post(f"/api/notices/{ids['notice_id']}/publish", json={}).json()
    slug = owner.get("/api/me").json()["org"]["slug"]
    assert pub["public_url"] == f"http://testserver/p/{slug}/n/{ids['notice_id']}"
    assert pub["version_hash"] == fix["notice_version_hash"]
    again = owner.get(f"/api/fixes/{ids['fix_id']}").json()
    assert again["notice_published"] is True and again["public_url"] == pub["public_url"]
    notices = owner.get("/api/notices").json()
    assert notices[0]["id"] == ids["notice_id"] and notices[0]["version"] == 1

    anon = client_factory()
    r = anon.get(f"/p/{slug}/n/{ids['notice_id']}", headers={"Accept": "application/json"})
    assert r.status_code == 200, r.text
    pn = r.json()
    assert pn["org_slug"] == slug and pn["version_hash"] == fix["notice_version_hash"]
    assert pn["contact"]["email"] == "fest-desk@example.org" and pn["response_days"] == 90
    assert pn["request_types"] == ["access", "correction", "erasure", "grievance", "nomination"]
    r = anon.get(f"/p/{slug}/n/{ids['notice_id']}", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"].startswith("http://localhost:5173/p/")
    assert anon.get(f"/p/wrong-slug/n/{ids['notice_id']}", headers={"Accept": "application/json"}).status_code == 404


def test_public_actions_ledger_close_and_purge(owner, golden_flow, client_factory, monkeypatch) -> None:
    from app.core.config import get_settings
    from app.notify import n8n

    ids = golden_flow(owner)
    slug = owner.get("/api/me").json()["org"]["slug"]
    base = f"/p/{slug}/n/{ids['notice_id']}"
    anon = client_factory()
    c1 = anon.post(f"{base}/consent", json={"email": "Asha.Student@Example.com "})
    assert c1.status_code == 200 and c1.json()["reference"].startswith("CON-") and "due_at" not in c1.json()
    w1 = anon.post(f"{base}/withdraw", json={"email": "asha.student@example.com"})
    assert w1.status_code == 200 and w1.json()["reference"].startswith("WDR-")

    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(get_settings(), "n8n_webhook_base", "http://n8n.test/webhook")
    monkeypatch.setattr(n8n, "post_json", lambda url, payload: calls.append((url, payload)) or True)
    before = datetime.now(UTC)
    r = anon.post(f"{base}/request", json={"type": "erasure", "contact": "asha.student@example.com",
                                          "details": "Please delete my registration."})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["reference"].startswith("REQ-") and len(res["reference"]) == 10
    due = datetime.fromisoformat(res["due_at"])
    assert before + timedelta(days=90) <= due <= datetime.now(UTC) + timedelta(days=90)
    assert calls and calls[0][0] == "http://n8n.test/webhook/request-created"
    payload = calls[0][1]
    assert set(payload) == {"request_id", "reference", "type", "due_at", "org_contact_email", "requester_email",
                            "org_name", "org_contact_name", "form_title", "received_at", "notice_url"}
    assert payload["org_contact_email"] == "fest-desk@example.org" and payload["type"] == "erasure"

    monkeypatch.setattr(get_settings(), "n8n_webhook_base", "")
    r2 = anon.post(f"{base}/request", json={"type": "access", "contact": "+91 98765 43210", "details": ""})
    assert r2.status_code == 200

    outbox = owner.get("/api/outbox").json()
    vias = sorted(e["via"] for e in outbox)
    assert vias.count("n8n") == 2 and vias.count("outbox") == 1  # phone requester gets no email
    assert all(DISCLAIMER in e["body"] for e in outbox)

    consents = owner.get("/api/consents").json()
    assert [c["action"] for c in consents] == ["withdrawn", "given"]
    assert consents[0]["principal_ref"] == consents[1]["principal_ref"] and len(consents[0]["principal_ref"]) == 24
    assert "asha" not in str(consents).lower()

    reqs = {q["reference"]: q for q in owner.get("/api/requests").json()}
    erasure = reqs[res["reference"]]
    assert erasure["requester_contact_masked"] == "a***@example.com"
    assert erasure["days_left"] == 90 and erasure["deadline_state"] == "ok" and erasure["status"] == "open"
    assert reqs[r2.json()["reference"]]["requester_contact_masked"] == "********3210"
    assert len(owner.get("/api/requests?status=open").json()) == 2

    dash = owner.get("/api/dashboard").json()
    assert dash["consents_given"] == 1 and dash["consents_withdrawn"] == 1 and dash["open_requests"] == 2
    assert dash["last_scan"]["scan_id"] == ids["scan_id"] and dash["reports_count"] == 1

    closed = owner.patch(f"/api/requests/{erasure['id']}", json={"status": "closed"}).json()
    assert closed["deadline_state"] == "closed" and closed["closed_at"]
    gap = datetime.fromisoformat(closed["purge_after"]) - datetime.fromisoformat(closed["closed_at"])
    assert gap == timedelta(days=30)

    internal = {"X-Internal-Token": "test-internal-token"}
    assert anon.post("/api/maintenance/purge", headers=internal).json() == {"purged": 0}
    from app.db.models import RightsRequestRow
    from app.db.session import session_scope

    with session_scope() as s:
        s.get(RightsRequestRow, uuid.UUID(erasure["id"])).purge_after = datetime.now(UTC) - timedelta(minutes=1)
    assert anon.post("/api/maintenance/purge", headers=internal).json() == {"purged": 1}
    purged = {q["reference"]: q for q in owner.get("/api/requests").json()}[res["reference"]]
    assert purged["requester_contact_masked"] == "(removed)" and purged["details"] == ""
    assert "asha" not in str(owner.get("/api/outbox").json()).lower()
    assert anon.post("/api/maintenance/purge", json={}, headers={"X-Internal-Token": "wrong"}).status_code == 401


def test_reminders_sent_once_per_stage(owner, golden_flow, client_factory) -> None:
    ids = golden_flow(owner)
    slug = owner.get("/api/me").json()["org"]["slug"]
    anon = client_factory()
    ref = anon.post(f"/p/{slug}/n/{ids['notice_id']}/request",
                    json={"type": "grievance", "contact": "parent@example.net", "details": ""}).json()["reference"]
    req = next(q for q in owner.get("/api/requests").json() if q["reference"] == ref)
    assert owner.post("/api/reminders/run", json={}).json() == {"sent": 0}
    from app.db.models import RightsRequestRow
    from app.db.session import session_scope

    with session_scope() as s:
        s.get(RightsRequestRow, uuid.UUID(req["id"])).due_at = datetime.now(UTC) + timedelta(days=5)
    assert owner.post("/api/reminders/run", json={}).json() == {"sent": 1}
    assert owner.post("/api/reminders/run", json={}).json() == {"sent": 0}
    soon = next(q for q in owner.get("/api/requests").json() if q["reference"] == ref)
    assert soon["deadline_state"] == "soon" and soon["days_left"] == 5
    with session_scope() as s:
        s.get(RightsRequestRow, uuid.UUID(req["id"])).due_at = datetime.now(UTC) - timedelta(days=2)
    assert owner.post("/api/reminders/run", json={}).json() == {"sent": 1}
    late = next(q for q in owner.get("/api/requests").json() if q["reference"] == ref)
    assert late["deadline_state"] == "overdue" and late["days_left"] < 0
    subjects = [e["subject"] for e in owner.get("/api/outbox").json()]
    assert any(s.startswith("Overdue:") for s in subjects) and any("due in 5 days" in s for s in subjects)
    assert owner.get("/api/dashboard").json()["overdue_requests"] == 1


def test_monitor_detects_change_and_rechecks(owner, golden_flow, monkeypatch, make_golden_form) -> None:
    from app.schemas.form import FormField, InputType
    from app.services import external

    ids = golden_flow(owner, publish=False)
    form_id = owner.get(f"/api/scans/{ids['scan_id']}").json()["form_id"]
    r = owner.post(f"/api/forms/{form_id}/monitor", json={"enabled": True})
    assert r.json() == {"form_id": form_id, "enabled": True}
    assert owner.post("/api/monitors/run", json={}).json() == {"checked": 1, "changed": []}

    def changed(url: str):
        form = make_golden_form(url)
        form.fields.append(FormField(field_id="f9", position=8, label="Blood group", input_type=InputType.short_text))
        return form.with_hash()

    monkeypatch.setattr(external, "fetch_google_form", changed)
    result = owner.post("/api/monitors/run", json={}).json()
    assert result["checked"] == 1 and len(result["changed"]) == 1
    change = result["changed"][0]
    assert change["form_id"] == form_id and isinstance(change["new_score"], int)
    new = owner.get(f"/api/scans/{change['scan_id']}").json()
    assert new["status"] == "checked" and new["purpose"] == "event_registration"
    assert next(f for f in new["fields"] if f["field_id"] == "f3")["necessity"]["answer"] is True
    assert any(e["subject"] == f"Your form changed. New score: {change['new_score']}"
               for e in owner.get("/api/outbox").json())
    assert owner.get("/api/dashboard").json()["monitored_forms"] == 1


def test_paper_edit_step(owner, monkeypatch, sse) -> None:
    pytest.importorskip("app.classify.keyword_fallback")
    from app.schemas.form import FormField, NormalisedForm, SourceType
    from app.security import uploads
    from app.services import external

    form = NormalisedForm(source_type=SourceType.paper, title="Clinic intake (sample)", fields=[
        FormField(field_id="p1", position=0, label="Patient nme"),
        FormField(field_id="p2", position=1, label="Phone"),
    ]).with_hash()
    monkeypatch.setattr(external, "ocr_paper", lambda data, filename, title, llm: (form, ["Low contrast photo"]))
    monkeypatch.setattr(external, "sniff_upload", lambda data, filename: uploads.UploadInfo(
        mime="image/png", kind="image", size=len(data)))
    r = owner.post("/api/scans", data={"source_type": "paper", "purpose": "patient_intake"},
                   files={"file": ("intake.png", b"\x89PNG fake bytes", "image/png")})
    assert r.status_code == 202, r.text
    scan_id = r.json()["scan_id"]
    assert ("status", {"status": "awaiting_review"}) in sse(owner, scan_id)
    detail = owner.get(f"/api/scans/{scan_id}").json()
    assert detail["warnings"][0] == "Low contrast photo"
    assert [q["key"] for q in detail["context_questions"]] == ["audience_may_include_children", "responses_digitised"]
    old_hash = detail["form"]["structure_hash"]
    d = owner.patch(f"/api/scans/{scan_id}/fields/p1", json={"label": "Patient name"}).json()
    assert d["fields"][0]["label"] == "Patient name" and d["form"]["structure_hash"] != old_hash
    d = owner.patch(f"/api/scans/{scan_id}", json={"add_field": {"label": "Upload old reports", "input_type": "file_upload"}}).json()
    assert len(d["fields"]) == 3 and d["fields"][2]["field_id"] == "p3"
    assert "upload_safeguards_confirmed" in [q["key"] for q in d["context_questions"]]
    d = owner.patch(f"/api/scans/{scan_id}", json={"remove_field_id": "p2"}).json()
    assert [f["field_id"] for f in d["fields"]] == ["p1", "p3"]
    d = owner.patch(f"/api/scans/{scan_id}/fields/p3", json={"data_type": "health_information"}).json()
    p3 = d["fields"][1]
    assert p3["data_type"] == "health_information" and p3["label_source"] == "user" and p3["is_personal_data"]
    d = owner.patch(f"/api/scans/{scan_id}", json={"signal_overrides": {"contact_person": "true"}}).json()
    assert d["signals"]["contact_person"]["value"] == "true" and d["signals"]["contact_person"]["source"] == "user"
    assert owner.patch(f"/api/scans/{scan_id}", json={"signal_overrides": {"bogus": "true"}}).status_code == 400
    r = owner.post(f"/api/scans/{scan_id}/rescan", json={})
    assert r.status_code == 400 and "upload" in r.json()["detail"]


def test_paper_title_from_heading_and_photo_error(owner, monkeypatch, sse) -> None:
    """The OCR heading names a paper scan (file name only as fallback); unreadable photos get a photo message."""
    pytest.importorskip("app.classify.keyword_fallback")
    from app.schemas.form import FormField, NormalisedForm, SourceType
    from app.security import uploads
    from app.services import external
    from app.services.scan_job import PHOTO_FAILED

    monkeypatch.setattr(external, "sniff_upload", lambda data, filename: uploads.UploadInfo(
        mime="image/png", kind="image", size=len(data)))
    untitled = NormalisedForm(source_type=SourceType.paper, title="", fields=[
        FormField(field_id="p1", position=0, label="Name")]).with_hash()
    monkeypatch.setattr(external, "ocr_paper", lambda data, filename, title, llm: (untitled, []))
    r = owner.post("/api/scans", data={"source_type": "paper"},
                   files={"file": ("volunteer_form.png", b"\x89PNG fake bytes", "image/png")})
    scan_id = r.json()["scan_id"]
    assert ("status", {"status": "awaiting_review"}) in sse(owner, scan_id)
    assert owner.get(f"/api/scans/{scan_id}").json()["title"] == "volunteer_form"

    def broken(data, filename, title, llm):
        raise RuntimeError("tesseract timed out")

    monkeypatch.setattr(external, "ocr_paper", broken)
    r = owner.post("/api/scans", data={"source_type": "paper"},
                   files={"file": ("blurry.png", b"\x89PNG fake bytes", "image/png")})
    scan_id = r.json()["scan_id"]
    assert ("status", {"status": "error"}) in sse(owner, scan_id)
    assert owner.get(f"/api/scans/{scan_id}").json()["error"] == PHOTO_FAILED
