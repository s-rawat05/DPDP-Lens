"""Idempotent demo seed: the SAMPLE organisation "GEHU Fest Committee" with the fest fixture scanned
(offline keyword classifier), reviewed with the fixture's answers, checked, fixed and its notice
published. Every number shown for it is computed by the normal pipeline. No consents or requests
are seeded."""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from sqlalchemy import select

from app.api.models_scan import FixBody
from app.core.config import REPO_ROOT, get_settings
from app.db.models import Notice, Organisation, Scan
from app.db.session import new_session, session_scope
from app.schemas.form import NormalisedForm
from app.services.checks import run_scan_check
from app.services.fixes import create_fix, notice_url, publish_notice
from app.services.orgs import create_org, create_user, find_user_by_email
from app.services.scan_job import classify_scan
from app.services.scans import add_event, find_or_create_form, new_scan

log = logging.getLogger(__name__)
SAMPLE_NAME = "GEHU Fest Committee"
SAMPLE_SLUG = "gehu-fest-committee"
SAMPLE_CONTACT = {"contact_name": "Fest Committee Desk", "contact_email": "fest-committee@example.edu"}
FIXTURE = REPO_ROOT / "fixtures" / "fest_registration_form.json"


def _ensure_org_and_user() -> tuple[Any, bool]:
    s = get_settings()
    with session_scope() as db:
        org = db.execute(select(Organisation).where(Organisation.slug == SAMPLE_SLUG)).scalar_one_or_none()
        if org is None:
            org = create_org(db, name=SAMPLE_NAME, org_type="educational_institution", is_sample=True,
                             slug=SAMPLE_SLUG, **SAMPLE_CONTACT)
        user = find_user_by_email(db, s.demo_email)
        if user is None:
            create_user(db, org, s.demo_email, s.demo_password, role="owner")
        elif user.org_id != org.id:
            log.warning("The demo email already belongs to another organisation; not reusing it")
        published = db.execute(select(Notice.id).where(Notice.org_id == org.id,
                                                       Notice.published_at.is_not(None))).first()
        return org.id, published is not None


T = TypeVar("T")


def _need(value: T | None, what: str) -> T:
    if value is None:
        raise RuntimeError(f"Seeding failed: the sample {what} disappeared")
    return value


def seed() -> dict[str, Any]:
    org_id, done = _ensure_org_and_user()
    if done:
        return {"org_slug": SAMPLE_SLUG, "created": False}
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    form = NormalisedForm.model_validate(fixture["form"]).with_hash()
    with session_scope() as db:
        org = _need(db.get(Organisation, org_id), "organisation")
        form_row = find_or_create_form(db, org, source_type=form.source_type.value, source_url=None, title=form.title)
        scan = new_scan(db, org, source_type=form.source_type.value, source_url=None, purpose=fixture["purpose"],
                        form=form_row, title=form.title, status="scanning", sample=True)
        add_event(db, scan, "scan", "active", "Reading the sample form")
        scan_id = scan.id
    if not classify_scan(scan_id, form, llm=None):  # offline keyword classifier, always
        raise RuntimeError("Seeding failed while labelling the sample form")
    with session_scope() as db:
        scan = _need(db.get(Scan, scan_id), "scan")
        scan.necessity_answers = {k: bool(v) for k, v in fixture.get("necessity_answers", {}).items()}
        scan.context_answers = {k: bool(v) for k, v in fixture.get("context_answers", {}).items()}
    with new_session() as db:
        org = _need(db.get(Organisation, org_id), "organisation")
        scan = _need(db.get(Scan, scan_id), "scan")
        report = run_scan_check(db, org, scan)
        fix = create_fix(db, org, report, FixBody())
        notice = _need(db.get(Notice, fix.notice_id), "notice")
        publish_notice(db, org, notice)
        return {"org_slug": SAMPLE_SLUG, "created": True, "score": report.score,
                "notice_url": notice_url(org, notice.id)}
