"""Integration points used outside the HTTP routes: the fix step receives the checked purpose and
ruleset, and the RQ worker / in-process scheduler entry points run with no arguments."""

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

pytestmark = pytest.mark.db


@pytest.fixture
def owner(signup):
    c = signup("Jobs Committee (test)", "educational_institution")
    r = c.patch("/api/org", json={"contact_name": "Jobs Desk", "contact_email": "jobs-desk@example.org"})
    assert r.status_code == 200
    return c


def test_fix_receives_scan_purpose(owner, golden_flow, golden, monkeypatch) -> None:
    from app.fix import service as fix_service

    seen: dict[str, object] = {}
    real = fix_service.build_fix_bundle

    def spy(*args, **kwargs):
        seen.update(purpose=kwargs.get("purpose"), ruleset=kwargs.get("ruleset"))
        return real(*args, **kwargs)

    monkeypatch.setattr(fix_service, "build_fix_bundle", spy)
    golden_flow(owner, publish=False)
    assert seen["purpose"] == golden["purpose"] and seen["ruleset"] is not None


def test_background_job_entry_points(owner, golden_flow, client_factory, monkeypatch) -> None:
    """The RQ worker and the in-process scheduler call these with no arguments."""
    from app.db.models import RightsRequestRow
    from app.db.session import session_scope
    from app.jobs import tasks
    from app.jobs.scheduler import JOBS

    def no_network(_form_row):
        raise RuntimeError("no network in tests")

    monkeypatch.setattr("app.services.monitors.refetch", no_network)
    ids = golden_flow(owner)
    slug = owner.get("/api/me").json()["org"]["slug"]
    ref = client_factory().post(f"/p/{slug}/n/{ids['notice_id']}/request",
                                json={"type": "access", "contact": "jobs@example.net", "details": ""}).json()["reference"]
    req = next(q for q in owner.get("/api/requests").json() if q["reference"] == ref)
    ist = ZoneInfo("Asia/Kolkata")
    tomorrow_noon = datetime.combine(datetime.now(ist).date() + timedelta(days=1), time(12), tzinfo=ist)
    with session_scope() as s:
        s.get(RightsRequestRow, uuid.UUID(req["id"])).due_at = tomorrow_noon
    jobs = {name: fn for name, _every, fn in JOBS}
    assert set(jobs) == {"reminders", "purge", "monitors"}
    assert jobs["reminders"]() >= 1
    assert tasks.run_reminders_job() == 0  # each stage is sent once
    assert f"Reminder: rights request {ref} is due tomorrow" in [e["subject"] for e in owner.get("/api/outbox").json()]
    assert isinstance(tasks.run_purge_job(), int) and isinstance(jobs["purge"](), int)
    form_id = owner.get(f"/api/scans/{ids['scan_id']}").json()["form_id"]
    assert owner.post(f"/api/forms/{form_id}/monitor", json={"enabled": True}).status_code == 200
    assert tasks.run_monitors_job() >= 1 and jobs["monitors"]() >= 1
