"""Deadline reminders for open rights requests: one email each at T-7, T-1 and when overdue."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Notice, Organisation, RightsRequestRow
from app.db.session import session_scope
from app.ledger.requests import IST, days_left
from app.notify.email import send_email
from app.services.orgs import notification_address

STAGE_FLAGS = {"t7": ("reminded_t7",), "t1": ("reminded_t7", "reminded_t1"),
               "overdue": ("reminded_t7", "reminded_t1", "reminded_overdue")}


def stage_for(left: int) -> str | None:
    if left < 0:
        return "overdue"
    if left <= 1:
        return "t1"
    if left <= 7:
        return "t7"
    return None


def _message(req: RightsRequestRow, stage: str, left: int, form_title: str) -> tuple[str, str]:
    due = req.due_at.astimezone(IST).strftime("%d %B %Y")
    if stage == "overdue":
        subject = f"Overdue: rights request {req.reference} was due on {due}"
        lead = f"Rights request {req.reference} ({req.type}) was due on {due} and is still {req.status.replace('_', ' ')}."
    elif stage == "t1":
        when = "today" if left == 0 else "tomorrow"
        subject = f"Reminder: rights request {req.reference} is due {when}"
        lead = f"Rights request {req.reference} ({req.type}) is due {when}, {due}."
    else:
        subject = f"Reminder: rights request {req.reference} is due in {left} days"
        lead = f"Rights request {req.reference} ({req.type}) is due on {due}, in {left} days."
    body = f"{lead}\nForm: {form_title}\nOpen DPDP Lens (Consent & Requests) to respond and update its status."
    return subject, body


def run_reminders(session: Session, *, org_id: uuid.UUID | None = None, now: datetime | None = None) -> int:
    stmt = select(RightsRequestRow).where(RightsRequestRow.status.in_(("open", "in_progress")))
    if org_id is not None:
        stmt = stmt.where(RightsRequestRow.org_id == org_id)
    sent = 0
    orgs: dict[uuid.UUID, Organisation | None] = {}
    for req in session.execute(stmt).scalars():
        left = days_left(req.due_at, now)
        stage = stage_for(left)
        if stage is None or getattr(req, STAGE_FLAGS[stage][-1]):
            continue
        if req.org_id not in orgs:
            orgs[req.org_id] = session.get(Organisation, req.org_id)
        org = orgs[req.org_id]
        if org is None:
            continue
        notice = session.get(Notice, req.notice_id)
        subject, body = _message(req, stage, left, notice.form_title if notice else "")
        if send_email(session, to=notification_address(session, org), subject=subject, body=body,
                      org_id=org.id, request_id=req.id) is None:
            continue
        for flag in STAGE_FLAGS[stage]:
            setattr(req, flag, True)
        sent += 1
    session.commit()
    return sent


def run_reminders_all() -> int:
    with session_scope() as s:
        return run_reminders(s)
