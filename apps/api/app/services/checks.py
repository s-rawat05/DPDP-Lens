"""Run the rule engine on a reviewed scan and store the report; build the Report API shape."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Form, Organisation, ReportRow, Scan
from app.schemas.check import CheckContext, CheckReport, OrgType
from app.services import external
from app.services.review import labels_for_form, load_form, load_labels, load_signals, purpose_for
from app.services.scans import STILL_RUNNING, add_event, latest_fix_for_report, set_status

CHECKABLE = ("awaiting_review", "checked", "fixed")


def build_context(scan: Scan, org: Organisation) -> CheckContext:
    form = load_form(scan)
    if form is None:
        raise HTTPException(status_code=409, detail=STILL_RUNNING)
    try:
        org_type = OrgType(org.org_type)
    except ValueError:
        org_type = OrgType.other
    return CheckContext(
        form=form,
        labels=labels_for_form(form, load_labels(scan)),
        signals=load_signals(scan),
        purpose=purpose_for(scan),
        org_type=org_type,
        necessity_answers={k: bool(v) for k, v in (scan.necessity_answers or {}).items() if v is not None},
        context_answers={k: bool(v) for k, v in (scan.context_answers or {}).items() if v is not None},
        field_purposes={k: str(v) for k, v in (scan.field_purposes or {}).items()},
    )


def run_scan_check(session: Session, org: Organisation, scan: Scan) -> ReportRow:
    """awaiting_review -> checking -> checked. Commits."""
    if scan.status == "crawled":
        raise HTTPException(status_code=400, detail="Open one of the forms found on this website to check it.")
    if scan.status not in CHECKABLE:
        raise HTTPException(status_code=409, detail=STILL_RUNNING)
    if scan.purpose is None and scan.suggested_purpose is None:
        raise HTTPException(status_code=400, detail="Please choose what this form is for before running the check.")
    ctx = build_context(scan, org)
    if scan.purpose is None:
        scan.purpose = ctx.purpose.value
    set_status(session, scan, "checking")
    add_event(session, scan, "check", "active", "Checking the form against the rule list")
    session.commit()
    try:
        report: CheckReport = external.run_check(ctx)
    except Exception:
        set_status(session, scan, "awaiting_review")
        add_event(session, scan, "check", "error", "The check could not finish. Please try again.")
        session.commit()
        raise
    row = ReportRow(id=uuid.uuid4(), org_id=scan.org_id, scan_id=scan.id, form_id=scan.form_id,
                    purpose=ctx.purpose.value, report=report.model_dump(mode="json"), score=report.score,
                    rules_version=report.rules_version)
    session.add(row)
    if scan.form_id is not None:
        form_row = session.get(Form, scan.form_id)
        if form_row is not None:
            form_row.last_scan_id = scan.id
    set_status(session, scan, "checked")
    issues = report.counts.issues
    add_event(session, scan, "check", "done",
              f"Readiness score {report.score}/100 with {issues} issue{'s' if issues != 1 else ''} to fix")
    session.commit()
    return row


def report_to_api(session: Session, row: ReportRow) -> dict[str, Any]:
    scan = session.get(Scan, row.scan_id)
    form_row = session.get(Form, row.form_id) if row.form_id else None
    fix = latest_fix_for_report(session, row.id)
    data = dict(row.report)
    data.pop("open_questions", None)
    return {
        **data,
        "id": str(row.id),
        "scan_id": str(row.scan_id),
        "form_id": str(row.form_id) if row.form_id else "",
        "form_title": (scan.title if scan else "") or (form_row.title if form_row else "") or "Untitled form",
        "source_type": scan.source_type if scan else "google_form",
        "source_url": scan.source_url if scan else None,
        "created_at": row.created_at,
        "purpose": row.purpose,
        "fix_id": str(fix.id) if fix else None,
        "monitor_enabled": bool(form_row.monitor_enabled) if form_row else False,
        "sample": bool(scan.sample) if scan else False,
    }


def report_summaries(session: Session, org_id: uuid.UUID, limit: int = 200) -> list[dict[str, Any]]:
    rows = session.execute(
        select(ReportRow, Scan).join(Scan, Scan.id == ReportRow.scan_id)
        .where(ReportRow.org_id == org_id).order_by(ReportRow.created_at.desc()).limit(limit)
    ).all()
    return [{
        "id": str(r.id),
        "scan_id": str(r.scan_id),
        "form_title": s.title or "Untitled form",
        "source_type": s.source_type,
        "score": r.score,
        "issues": int((r.report.get("counts") or {}).get("issues", 0)),
        "created_at": r.created_at,
        "sample": bool(s.sample),
    } for r, s in rows]
