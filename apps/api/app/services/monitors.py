"""Re-scan monitoring: re-fetch monitored forms, compare structure_hash and, when a form changed,
create a new scan, classify it, carry over the owner's review (by field label), auto-check it and
email "Your form changed. New score: X"."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Form, Organisation, Scan
from app.db.session import session_scope
from app.notify.email import send_email
from app.schemas.form import NormalisedForm
from app.services import external
from app.services.checks import run_scan_check
from app.services.orgs import notification_address
from app.services.review import PURPOSE_STATED_PREFIX
from app.services.scan_job import classify_scan
from app.services.scans import add_event, new_scan

log = logging.getLogger(__name__)


@dataclass
class MonitorRun:
    checked: int = 0
    changed: list[dict[str, Any]] = field(default_factory=list)


def _norm(label: str) -> str:
    return " ".join(label.lower().split())


def refetch(form_row: Form) -> NormalisedForm:
    url = form_row.source_url or ""
    if form_row.source_type == "google_form":
        form = external.fetch_google_form(url)
    else:
        forms = external.fetch_page_forms(url)
        same = [f for f in forms if f.title == form_row.title]
        if same:
            form = same[0]
        elif len(forms) == 1:
            form = forms[0]
        else:
            raise LookupError("form not found on the page any more")
    return form if form.structure_hash else form.with_hash()


def carry_over(prev: Scan, scan: Scan) -> None:
    """Copy purpose, answers, user labels and field purposes from prev to scan, matching by label."""
    prev_fields = {f["field_id"]: _norm(f.get("label", "")) for f in (prev.form or {}).get("fields", [])}
    new_by_label = {_norm(f.get("label", "")): f["field_id"] for f in (scan.form or {}).get("fields", [])}
    remap = {old: new_by_label[lab] for old, lab in prev_fields.items() if lab in new_by_label}
    scan.purpose = prev.purpose or scan.purpose
    ctx: dict[str, Any] = {}
    for key, value in (prev.context_answers or {}).items():
        if key.startswith(PURPOSE_STATED_PREFIX):
            old = key[len(PURPOSE_STATED_PREFIX):]
            if old in remap:
                ctx[PURPOSE_STATED_PREFIX + remap[old]] = value
        else:
            ctx[key] = value
    scan.context_answers = ctx
    scan.necessity_answers = {remap[k]: v for k, v in (prev.necessity_answers or {}).items() if k in remap}
    scan.field_purposes = {remap[k]: v for k, v in (prev.field_purposes or {}).items() if k in remap}
    user_labels = {remap[lab["field_id"]]: lab for lab in (prev.labels or [])
                   if lab.get("label_source") == "user" and lab.get("field_id") in remap}
    labels = []
    for lab in scan.labels or []:
        user_lab = user_labels.get(lab.get("field_id"))
        labels.append({**lab, **{k: user_lab[k] for k in ("data_type", "is_personal_data", "label_source",
                                                              "confidence", "reason")}} if user_lab else lab)
    scan.labels = labels


def _check_one(session: Session, form_row: Form, llm: Any, result: MonitorRun) -> None:
    try:
        fresh = refetch(form_row)
    except Exception as exc:  # noqa: BLE001 - one broken form must not stop the run
        log.warning("Monitor: could not re-fetch form %s (%s)", form_row.id, type(exc).__name__)
        return
    form_row.last_checked_at = datetime.now(UTC)
    if fresh.structure_hash == form_row.structure_hash:
        session.commit()
        return
    org = session.get(Organisation, form_row.org_id)
    prev = session.get(Scan, form_row.last_scan_id) if form_row.last_scan_id else None
    if org is None:
        return
    scan = new_scan(session, org, source_type=form_row.source_type, source_url=form_row.source_url,
                    purpose=prev.purpose if prev else None, form=form_row, title=fresh.title or form_row.title,
                    status="scanning")
    add_event(session, scan, "scan", "active", "The form changed, so we are checking it again")
    session.commit()
    scan_id = scan.id
    ok = classify_scan(scan_id, fresh, llm=llm, carry=(lambda s: carry_over(prev, s)) if prev else None)
    rescanned = session.get(Scan, scan_id, populate_existing=True)
    new_score: int | None = None
    if ok and rescanned is not None and (rescanned.purpose or rescanned.suggested_purpose):
        try:
            new_score = run_scan_check(session, org, rescanned).score
        except Exception as exc:  # noqa: BLE001 - leave the scan for manual review
            log.warning("Monitor: auto-check failed for scan %s (%s)", scan_id, type(exc).__name__)
    title = fresh.title or form_row.title or "Your form"
    score_text = f"{new_score}/100" if new_score is not None else "not available yet (please review the labels)"
    send_email(session, to=notification_address(session, org), org_id=org.id,
               subject=f"Your form changed. New score: {new_score if new_score is not None else 'pending'}",
               body=(f'We noticed that "{title}" changed, so we checked it again.\n'
                     f"Your form changed. New score: {score_text}.\nOpen DPDP Lens to see the new report."))
    session.commit()
    result.changed.append({"form_id": str(form_row.id), "title": title, "new_score": new_score,
                           "scan_id": str(scan_id)})


def run_monitors(session: Session, *, org_id: uuid.UUID | None = None) -> MonitorRun:
    stmt = select(Form).where(Form.monitor_enabled.is_(True), Form.source_url.is_not(None),
                              Form.source_type.in_(("google_form", "website")))
    if org_id is not None:
        stmt = stmt.where(Form.org_id == org_id)
    forms = list(session.execute(stmt.order_by(Form.created_at)).scalars())
    result = MonitorRun()
    llm = external.llm_client() if forms else None
    for form_row in forms:
        result.checked += 1
        _check_one(session, form_row, llm, result)
    return result


def run_monitors_all() -> MonitorRun:
    with session_scope() as s:
        return run_monitors(s)
