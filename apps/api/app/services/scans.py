"""Scan rows: creation, progress events, summaries and status helpers."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import FixRow, Form, Organisation, ReportRow, Scan, ScanEventRow

TERMINAL = ("awaiting_review", "checked", "fixed", "crawled", "error")
EDITABLE = ("awaiting_review", "checked", "fixed")
STILL_RUNNING = "This scan is still running. Please wait a moment and try again."


def now_utc() -> datetime:
    return datetime.now(UTC)


def add_event(session: Session, scan: Scan, step: str, state: str, message: str) -> ScanEventRow:
    """Progress line shown in the scan stepper. Messages are plain and never contain personal data."""
    row = ScanEventRow(org_id=scan.org_id, scan_id=scan.id, step=step, state=state, message=message[:300],
                       at=now_utc())
    session.add(row)
    return row


def set_status(session: Session, scan: Scan, status: str, *, error: str | None = None) -> None:
    scan.status = status
    scan.updated_at = now_utc()
    if error is not None:
        scan.error = error


def site_title(url: str | None) -> str:
    host = urlsplit(url or "").netloc
    return f"Website: {host}" if host else "Website"


def find_or_create_form(session: Session, org: Organisation, *, source_type: str, source_url: str | None,
                        title: str = "", match_title: bool = False,
                        exclude: set[uuid.UUID] | None = None) -> Form:
    """One forms row per (org, source) for link-based forms so re-scans and monitors share it.
    Website pages can hold several forms, so those also match on the form title."""
    if source_url and source_type != "paper":
        stmt = select(Form).where(Form.org_id == org.id, Form.source_type == source_type,
                                  Form.source_url == source_url)
        if match_title:
            stmt = stmt.where(Form.title == title)
        for existing in session.execute(stmt.order_by(Form.created_at)).scalars():
            if not exclude or existing.id not in exclude:
                return existing
    form = Form(id=uuid.uuid4(), org_id=org.id, source_type=source_type, source_url=source_url, title=title)
    session.add(form)
    session.flush()
    return form


def new_scan(session: Session, org: Organisation, *, source_type: str, source_url: str | None,
             purpose: str | None, form: Form | None, parent: Scan | None = None, title: str = "",
             status: str = "queued", sample: bool = False) -> Scan:
    scan = Scan(
        id=uuid.uuid4(),
        org_id=org.id,
        form_id=form.id if form else None,
        parent_scan_id=parent.id if parent else None,
        source_type=source_type,
        source_url=source_url,
        title=title or (form.title if form else "") or (site_title(source_url) if source_type == "website" else ""),
        status=status,
        purpose=purpose,
        org_type=org.org_type,
        labels=[],
        signals={},
        necessity_answers={},
        context_answers={},
        field_purposes={},
        warnings=[],
        sample=sample or org.is_sample,
        created_at=now_utc(),  # not the transaction's now(): sibling scans keep their creation order
        updated_at=now_utc(),
    )
    session.add(scan)
    session.flush()
    if form is not None:
        form.last_scan_id = scan.id
    return scan


def latest_reports(session: Session, scan_ids: list[uuid.UUID]) -> dict[uuid.UUID, ReportRow]:
    if not scan_ids:
        return {}
    rows = session.execute(
        select(ReportRow).where(ReportRow.scan_id.in_(scan_ids)).order_by(ReportRow.created_at)
    ).scalars().all()
    out: dict[uuid.UUID, ReportRow] = {}
    for row in rows:  # ascending: the last one wins
        out[row.scan_id] = row
    return out


def latest_fix_for_report(session: Session, report_id: uuid.UUID | None) -> FixRow | None:
    if report_id is None:
        return None
    return session.execute(
        select(FixRow).where(FixRow.report_id == report_id).order_by(FixRow.created_at.desc()).limit(1)
    ).scalars().first()


def scan_summary(scan: Scan, report: ReportRow | None) -> dict[str, Any]:
    return {
        "id": str(scan.id),
        "form_id": str(scan.form_id) if scan.form_id else None,
        "title": scan.title or "Untitled form",
        "source_type": scan.source_type,
        "source_url": scan.source_url,
        "status": scan.status,
        "purpose": scan.purpose,
        "created_at": scan.created_at,
        "score": report.score if report else None,
        "report_id": str(report.id) if report else None,
        "parent_scan_id": str(scan.parent_scan_id) if scan.parent_scan_id else None,
    }


def event_to_api(row: ScanEventRow) -> dict[str, Any]:
    return {"step": row.step, "state": row.state, "message": row.message, "at": row.at}


def scan_events(session: Session, scan_id: uuid.UUID) -> list[ScanEventRow]:
    return list(session.execute(
        select(ScanEventRow).where(ScanEventRow.scan_id == scan_id).order_by(ScanEventRow.at, ScanEventRow.id)
    ).scalars())


def children_of(session: Session, scan: Scan) -> list[Scan]:
    return list(session.execute(
        select(Scan).where(Scan.parent_scan_id == scan.id, Scan.org_id == scan.org_id).order_by(Scan.created_at)
    ).scalars())
