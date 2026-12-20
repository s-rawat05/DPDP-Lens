"""Consent ledger: who (as an org-salted hash) gave or withdrew consent to which notice version.

Each record stores notice_version_hash so the organisation can show which exact notice the
person saw (Section 6(10) puts the burden of proving consent on the Data Fiduciary).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import ConsentRecordRow, Notice, Organisation
from app.db.repo import TenantRepo
from app.ledger.crypto import make_reference, principal_ref

Action = Literal["given", "withdrawn"]


def record_consent(session: Session, org: Organisation, notice: Notice, email: str,
                   action: Action) -> ConsentRecordRow:
    row = ConsentRecordRow(
        org_id=org.id,
        notice_id=notice.id,
        principal_ref=principal_ref(org.salt, email),
        action=action,
        notice_version_hash=notice.version_hash,
        reference=make_reference("CON" if action == "given" else "WDR"),
        at=datetime.now(UTC),
    )
    session.add(row)
    return row


def consent_to_api(row: ConsentRecordRow, form_title: str) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "notice_id": str(row.notice_id),
        "form_title": form_title,
        "principal_ref": row.principal_ref,
        "action": row.action,
        "notice_version_hash": row.notice_version_hash,
        "at": row.at,
    }


def list_consents(repo: TenantRepo, limit: int = 500) -> list[dict[str, Any]]:
    rows = repo.all(ConsentRecordRow, order_by=ConsentRecordRow.at.desc(), limit=limit)
    titles = {n.id: n.form_title for n in repo.all(Notice)}
    return [consent_to_api(r, titles.get(r.notice_id, "")) for r in rows]


def consent_counts(session: Session, org_id: Any, notice_id: Any = None) -> dict[str, int]:
    stmt = select(ConsentRecordRow.action, func.count()).where(ConsentRecordRow.org_id == org_id)
    if notice_id is not None:
        stmt = stmt.where(ConsentRecordRow.notice_id == notice_id)
    counts = dict(session.execute(stmt.group_by(ConsentRecordRow.action)).all())
    return {"given": int(counts.get("given", 0)), "withdrawn": int(counts.get("withdrawn", 0))}
