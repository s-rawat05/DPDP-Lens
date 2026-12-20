"""Email sending. Every email is also stored in outbox_emails (the in-app demo inbox).

EMAIL_MODE=smtp sends through Settings.smtp_host/port (Mailpit in the demo); EMAIL_MODE=outbox
only stores. via="n8n" records an email the n8n workflow will send (we do not send it ourselves).
Logs never contain addresses or bodies.
"""

from __future__ import annotations

import logging
import smtplib
import uuid
from email.message import EmailMessage
from typing import Literal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import OutboxEmailRow

log = logging.getLogger(__name__)
DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."
Via = Literal["smtp", "outbox", "n8n"]


def _clean_header(value: str) -> str:
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())[:300]


def _send_smtp(to: str, subject: str, body: str) -> bool:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as smtp:
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("SMTP send failed (%s); email kept in the outbox only", type(exc).__name__)
        return False


def send_email(session: Session, *, to: str, subject: str, body: str, org_id: uuid.UUID | None = None,
               request_id: uuid.UUID | None = None, via: Via | None = None) -> OutboxEmailRow | None:
    """Send (or record) one email and store it in outbox_emails. Returns None when `to` is empty."""
    to = _clean_header(to)
    if not to or "@" not in to:
        return None
    subject = _clean_header(subject)
    if DISCLAIMER not in body:
        body = f"{body.rstrip()}\n\n--\n{DISCLAIMER}\n"
    if via is None:
        via = "outbox"
        if get_settings().email_mode == "smtp" and _send_smtp(to, subject, body):
            via = "smtp"
    row = OutboxEmailRow(org_id=org_id, request_id=request_id, to_addr=to, subject=subject, body=body, via=via)
    session.add(row)
    return row


def outbox_to_api(row: OutboxEmailRow) -> dict[str, object]:
    return {
        "id": str(row.id),
        "to": row.to_addr,
        "subject": row.subject,
        "body": row.body,
        "created_at": row.created_at,
        "via": row.via,
    }
