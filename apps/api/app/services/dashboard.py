"""Dashboard numbers. Every number is computed from the database (no hard-coded values)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Form, Organisation, ReportRow, RightsRequestRow, Scan
from app.ledger.consents import consent_counts
from app.ledger.requests import SOON_DAYS, days_left, today_ist
from app.services.scans import latest_reports


def days_until_duties() -> int:
    return (get_settings().dpdp_duties_effective_date - today_ist()).days


def dashboard(session: Session, org: Organisation) -> dict[str, Any]:
    last = session.execute(
        select(Scan).where(Scan.org_id == org.id, Scan.parent_scan_id.is_(None))
        .order_by(Scan.created_at.desc()).limit(1)
    ).scalars().first()
    last_scan = None
    if last is not None:
        report = latest_reports(session, [last.id]).get(last.id)
        last_scan = {"scan_id": str(last.id), "report_id": str(report.id) if report else None,
                     "form_title": last.title or "Untitled form", "source_type": last.source_type,
                     "status": last.status, "score": report.score if report else None, "at": last.created_at}
    open_rows = list(session.execute(
        select(RightsRequestRow.due_at).where(RightsRequestRow.org_id == org.id,
                                              RightsRequestRow.status.in_(("open", "in_progress")))
    ).scalars())
    lefts = [days_left(due) for due in open_rows]
    consents = consent_counts(session, org.id)
    reports_count = session.execute(select(func.count()).select_from(ReportRow)
                                    .where(ReportRow.org_id == org.id)).scalar() or 0
    monitored = session.execute(select(func.count()).select_from(Form)
                                .where(Form.org_id == org.id, Form.monitor_enabled.is_(True))).scalar() or 0
    s = get_settings()
    return {
        "last_scan": last_scan,
        "requests_due_this_week": sum(1 for d in lefts if 0 <= d <= SOON_DAYS),
        "open_requests": len(lefts),
        "overdue_requests": sum(1 for d in lefts if d < 0),
        "consents_given": consents["given"],
        "consents_withdrawn": consents["withdrawn"],
        "reports_count": int(reports_count),
        "monitored_forms": int(monitored),
        "duties_effective_date": s.dpdp_duties_effective_date,
        "days_until_duties": days_until_duties(),
    }
