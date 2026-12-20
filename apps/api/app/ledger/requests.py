"""Rights-request ledger: deadlines, status changes and purging of requester contact details.

Deadlines are counted in calendar days in Asia/Kolkata. The response period is configurable per
organisation (default 90 days, see Settings.default_request_response_days).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Notice, Organisation, OutboxEmailRow, RightsRequestRow
from app.db.repo import TenantRepo
from app.ledger.crypto import decrypt_contact, encrypt_contact, make_reference, mask_contact

IST = ZoneInfo("Asia/Kolkata")
REQUEST_TYPES = ("access", "correction", "erasure", "grievance", "nomination")
REQUEST_STATUSES = ("open", "in_progress", "closed", "rejected")
CLOSED_STATUSES = ("closed", "rejected")
SOON_DAYS = 7


def today_ist(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(IST).date()


def days_left(due_at: datetime, now: datetime | None = None) -> int:
    return (due_at.astimezone(IST).date() - today_ist(now)).days


def deadline_state(status: str, left: int) -> str:
    if status in CLOSED_STATUSES:
        return "closed"
    if left < 0:
        return "overdue"
    if left <= SOON_DAYS:
        return "soon"
    return "ok"


def create_request(session: Session, org: Organisation, notice: Notice, *, req_type: str, contact: str,
                   details: str, now: datetime | None = None) -> RightsRequestRow:
    now = now or datetime.now(UTC)
    for _ in range(5):
        row = RightsRequestRow(
            org_id=org.id,
            notice_id=notice.id,
            reference=make_reference("REQ"),
            type=req_type,
            status="open",
            received_at=now,
            due_at=now + timedelta(days=org.request_response_days),
            requester_contact_enc=encrypt_contact(contact),
            details=details.strip(),
        )
        try:
            with session.begin_nested():
                session.add(row)
                session.flush()
            return row
        except IntegrityError:  # reference collision: try another
            continue
    raise RuntimeError("Could not allocate a request reference")


def request_to_api(row: RightsRequestRow, form_title: str, now: datetime | None = None) -> dict[str, Any]:
    left = days_left(row.due_at, now)
    return {
        "id": str(row.id),
        "reference": row.reference,
        "notice_id": str(row.notice_id),
        "form_title": form_title,
        "type": row.type,
        "status": row.status,
        "received_at": row.received_at,
        "due_at": row.due_at,
        "closed_at": row.closed_at,
        "purge_after": row.purge_after,
        "days_left": left,
        "deadline_state": deadline_state(row.status, left),
        "requester_contact_masked": mask_contact(decrypt_contact(row.requester_contact_enc)),
        "details": row.details,
    }


def list_requests(repo: TenantRepo, status: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    extra = [RightsRequestRow.status == status] if status else []
    rows = repo.all(RightsRequestRow, *extra, order_by=RightsRequestRow.received_at.desc(), limit=limit)
    titles = {n.id: n.form_title for n in repo.all(Notice)}
    return [request_to_api(r, titles.get(r.notice_id, "")) for r in rows]


def set_status(row: RightsRequestRow, status: str, org: Organisation, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    row.status = status
    row.updated_at = now
    if status in CLOSED_STATUSES:
        row.closed_at = row.closed_at or now
        row.purge_after = row.closed_at + timedelta(days=org.purge_after_days)
    else:
        row.closed_at = None
        row.purge_after = None


def purge_due(session: Session, *, org_id: Any = None, now: datetime | None = None) -> int:
    """Wipe requester contact + free-text details after purge_after. Returns rows purged."""
    now = now or datetime.now(UTC)
    stmt = select(RightsRequestRow).where(
        RightsRequestRow.purge_after.is_not(None),
        RightsRequestRow.purge_after <= now,
        RightsRequestRow.purged_at.is_(None),
    )
    if org_id is not None:
        stmt = stmt.where(RightsRequestRow.org_id == org_id)
    rows = list(session.execute(stmt).scalars())
    for row in rows:
        row.requester_contact_enc = None
        row.details = ""
        row.purged_at = now
        row.updated_at = now
        session.execute(
            update(OutboxEmailRow)
            .where(OutboxEmailRow.request_id == row.id)
            .values(to_addr="(removed)", body="(Removed after the request was closed.)")
        )
    return len(rows)
