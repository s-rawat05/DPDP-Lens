"""Public notice pages: notice JSON, consent, withdrawal and rights requests (no sign-in).

Only published notices are reachable. Consent records store an org-salted hash of the email,
never the email. A request's contact is encrypted at rest and purged after closure.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import Notice, Organisation, RightsRequestRow
from app.db.repo import parse_uuid
from app.ledger.consents import record_consent
from app.ledger.crypto import looks_like_email
from app.ledger.requests import IST, REQUEST_TYPES, create_request
from app.notify.email import send_email
from app.notify.n8n import n8n_enabled, notify_n8n
from app.services.fixes import DISCLAIMER, notice_url
from app.services.orgs import audit, notification_address

log = logging.getLogger(__name__)
NOT_FOUND = "This notice page doesn't exist or hasn't been published yet."
TYPE_TEXT = {"access": "access to your data", "correction": "correction of your data",
             "erasure": "erasure of your data", "grievance": "a grievance", "nomination": "a nomination"}


def published_notice(session: Session, org_slug: str, notice_id: str) -> tuple[Organisation, Notice]:
    nid = parse_uuid(notice_id)
    notice = session.get(Notice, nid) if nid else None
    org = session.get(Organisation, notice.org_id) if notice else None
    if notice is None or org is None or org.slug != org_slug or notice.published_at is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return org, notice


def public_notice(org: Organisation, notice: Notice) -> dict[str, Any]:
    return {
        "org_name": org.name,
        "org_slug": org.slug,
        "notice_id": str(notice.id),
        "form_title": notice.form_title,
        "notice_en": {"html": notice.en_html, "markdown": notice.en_markdown},
        "notice_hi": {"html": notice.hi_html, "markdown": notice.hi_markdown},
        "version_hash": notice.version_hash,
        "published_at": notice.published_at,
        "request_types": list(REQUEST_TYPES),
        "contact": {"name": org.contact_name, "email": org.contact_email, "phone": org.contact_phone,
                    "dpo_name": org.dpo_name},
        "response_days": org.request_response_days,
        "disclaimer": DISCLAIMER,
    }


def give_consent(session: Session, org: Organisation, notice: Notice, email: str, action: str) -> dict[str, Any]:
    row = record_consent(session, org, notice, email, "given" if action == "given" else "withdrawn")
    audit(session, f"consent_{row.action}", org_id=org.id, target_type="notice", target_id=notice.id)
    session.commit()
    if row.action == "given":
        message = f"Thank you. Your consent has been recorded. Your reference is {row.reference}."
    else:
        message = (f"Your consent has been withdrawn. Your reference is {row.reference}. "
                   f"{org.name} should stop using your data for this purpose.")
    return {"reference": row.reference, "message": message}


def _fmt_date(dt: datetime) -> str:
    return dt.astimezone(IST).strftime("%d %B %Y")


def _emails(org: Organisation, org_addr: str, notice: Notice, req: RightsRequestRow,
            contact: str) -> list[tuple[str, str, str]]:
    """(to, subject, body) for the organisation and, when the contact is an email, the requester."""
    due = _fmt_date(req.due_at)
    what = TYPE_TEXT.get(req.type, req.type)
    org_body = (f"A new rights request ({req.reference}) asks for {what}.\n"
                f"Form: {notice.form_title}\nReply to the requester at: {contact}\n"
                f"Please respond by {due} (in {org.request_response_days} days).\n"
                f"Track it in DPDP Lens under Consent & Requests.")
    out = [(org_addr, f"New rights request {req.reference}: please respond by {due}", org_body)]
    if looks_like_email(contact):
        req_body = (f"We received your request ({req.reference}) to {org.name} for {what}.\n"
                    f"They should respond by {due}.\nNotice: {notice_url(org, notice.id)}")
        out.append((contact.strip(), f"We received your request {req.reference}", req_body))
    return out


def make_request(session: Session, org: Organisation, notice: Notice, *, req_type: str, contact: str,
                 details: str) -> dict[str, Any]:
    contact = contact.strip()
    if not contact:
        raise HTTPException(status_code=400, detail="Please tell us how to contact you about this request.")
    req = create_request(session, org, notice, req_type=req_type, contact=contact, details=details)
    org_addr = notification_address(session, org)
    emails = _emails(org, org_addr, notice, req, contact)
    via = None
    if n8n_enabled():
        payload = {"request_id": str(req.id), "reference": req.reference, "type": req.type,
                   "due_at": req.due_at.isoformat(), "org_contact_email": org_addr,
                   "requester_email": contact if looks_like_email(contact) else "",
                   "org_name": org.name, "org_contact_name": org.contact_name or "",
                   "form_title": notice.form_title, "received_at": req.received_at.isoformat(),
                   "notice_url": notice_url(org, notice.id)}
        if notify_n8n("request-created", payload):
            via = "n8n"  # the n8n workflow sends both emails; we only record them
    for to, subject, body in emails:
        send_email(session, to=to, subject=subject, body=body, org_id=org.id, request_id=req.id,
                   via=via)  # type: ignore[arg-type]
    audit(session, "request_created", org_id=org.id, target_type="request", target_id=req.id)
    session.commit()
    return {
        "reference": req.reference,
        "message": (f"Your request has been sent to {org.name}. Your reference is {req.reference}. "
                    f"They should respond by {_fmt_date(req.due_at)}."),
        "due_at": req.due_at,
    }
