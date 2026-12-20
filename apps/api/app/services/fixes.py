"""Fix step: build the corrected form + EN/HI notice (app.fix), store it with a draft notice,
publish notices, and produce exports (txt/html/pdf/json)."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.models_scan import FixBody
from app.core.config import get_settings
from app.db.models import ConsentRecordRow, FixRow, Notice, Organisation, ReportRow, RightsRequestRow, Scan
from app.ledger.requests import today_ist
from app.schemas.check import CheckReport
from app.schemas.fix import NoticeDocument
from app.services import external
from app.services.orgs import org_profile
from app.services.review import load_form
from app.services.scans import add_event, set_status

DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."


def notice_url(org: Organisation, notice_id: uuid.UUID | str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/p/{org.slug}/n/{notice_id}"


def _clean_purposes(raw: dict[str, Any], field_ids: set[str]) -> dict[str, str]:
    return {k: str(v).strip()[:300] for k, v in raw.items() if k in field_ids and str(v).strip()}


def create_fix(session: Session, org: Organisation, report_row: ReportRow, body: FixBody) -> FixRow:
    scan = session.get(Scan, report_row.scan_id)
    form = load_form(scan) if scan else None
    if scan is None or form is None:
        raise ValueError("report without a scanned form")
    report = CheckReport.model_validate(report_row.report)
    field_ids = {f.field_id for f in form.fields}
    purposes = _clean_purposes({**(scan.field_purposes or {}), **(body.field_purposes or {})}, field_ids)
    scan.field_purposes = purposes
    deletion: date = body.deletion_date or (today_ist() + timedelta(days=org.default_retention_days))
    notice_id = uuid.uuid4()
    url = notice_url(org, notice_id)
    bundle = external.build_fix_bundle(form, report, org_profile(org), notice_url=url,
                                       withdraw_url=url + "#withdraw", request_url=url + "#request",
                                       deletion_date=deletion, field_purposes=purposes, llm=external.llm_client(),
                                       purpose=report_row.purpose or scan.purpose)
    fix = FixRow(id=uuid.uuid4(), org_id=org.id, report_id=report_row.id, scan_id=scan.id, form_id=scan.form_id,
                 notice_id=notice_id, bundle=bundle.model_dump(mode="json"))
    session.add(fix)
    session.flush()
    prev = session.execute(
        select(func.max(Notice.version)).where(Notice.org_id == org.id, Notice.form_id == scan.form_id)
    ).scalar() if scan.form_id else None
    session.add(Notice(
        id=notice_id, org_id=org.id, form_id=scan.form_id, fix_id=fix.id, version=int(prev or 0) + 1,
        version_hash=bundle.notice_version_hash, form_title=scan.title or form.title,
        en_markdown=bundle.notice_en.markdown, en_html=bundle.notice_en.html,
        hi_markdown=bundle.notice_hi.markdown, hi_html=bundle.notice_hi.html,
    ))
    set_status(session, scan, "fixed")
    add_event(session, scan, "fix", "done", "Built the corrected form and the English and Hindi notice")
    session.commit()
    return fix


def fix_to_api(session: Session, fix: FixRow) -> dict[str, Any]:
    b = fix.bundle
    notice = session.get(Notice, fix.notice_id)
    org = session.get(Organisation, fix.org_id)
    scan = session.get(Scan, fix.scan_id)
    published = notice is not None and notice.published_at is not None
    return {
        "id": str(fix.id),
        "report_id": str(fix.report_id),
        "scan_id": str(fix.scan_id),
        "form_title": (notice.form_title if notice else "") or (scan.title if scan else "") or "Untitled form",
        "created_at": fix.created_at,
        "corrected_form": b["corrected_form"],
        "notice_en": b["notice_en"],
        "notice_hi": b["notice_hi"],
        "notice_version_hash": b["notice_version_hash"],
        "rule3_coverage": b["rule3_coverage"],
        "google_form_description": b["google_form_description"],
        "html_snippet": b["html_snippet"],
        "notice_id": str(fix.notice_id),
        "notice_published": published,
        "public_url": notice_url(org, fix.notice_id) if (published and org) else None,
        "disclaimer": b.get("disclaimer") or DISCLAIMER,
    }


def publish_notice(session: Session, org: Organisation, notice: Notice) -> dict[str, Any]:
    if notice.published_at is None:
        notice.published_at = datetime.now(UTC)
        fix = session.get(FixRow, notice.fix_id) if notice.fix_id else None
        scan = session.get(Scan, fix.scan_id) if fix else None
        if scan is not None:
            add_event(session, scan, "prove", "done", "Published the notice page")
        session.commit()
    return {"notice_id": str(notice.id), "public_url": notice_url(org, notice.id),
            "published_at": notice.published_at, "version_hash": notice.version_hash}


def notice_summaries(session: Session, org: Organisation) -> list[dict[str, Any]]:
    notices = list(session.execute(
        select(Notice).where(Notice.org_id == org.id).order_by(Notice.created_at.desc())).scalars())
    consent = session.execute(
        select(ConsentRecordRow.notice_id, ConsentRecordRow.action, func.count())
        .where(ConsentRecordRow.org_id == org.id).group_by(ConsentRecordRow.notice_id, ConsentRecordRow.action)
    ).all()
    counts = {(n, a): int(c) for n, a, c in consent}
    open_req = dict(session.execute(
        select(RightsRequestRow.notice_id, func.count())
        .where(RightsRequestRow.org_id == org.id, RightsRequestRow.status.in_(("open", "in_progress")))
        .group_by(RightsRequestRow.notice_id)).all())
    return [{
        "id": str(n.id), "form_title": n.form_title, "version": n.version, "version_hash": n.version_hash,
        "published_at": n.published_at, "public_url": notice_url(org, n.id) if n.published_at else None,
        "consents_given": counts.get((n.id, "given"), 0), "consents_withdrawn": counts.get((n.id, "withdrawn"), 0),
        "open_requests": int(open_req.get(n.id, 0)),
    } for n in notices]


# ---- exports -------------------------------------------------------------------------------------


def _docs(fix: FixRow) -> tuple[NoticeDocument, NoticeDocument]:
    return (NoticeDocument.model_validate(fix.bundle["notice_en"]),
            NoticeDocument.model_validate(fix.bundle["notice_hi"]))


def export_filename(title: str, suffix: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "notice"
    return f"{base}-{suffix}"


def _with_disclaimer(text: str) -> str:
    return text if DISCLAIMER in text else f"{text.rstrip()}\n\n{DISCLAIMER}\n"


def notice_text(fix: FixRow, lang: str | None) -> str:
    en, hi = _docs(fix)
    docs = [en] if lang == "en" else [hi] if lang == "hi" else [en, hi]
    return _with_disclaimer("\n\n----------\n\n".join(d.plain_text for d in docs))


def notice_html(fix: FixRow, lang: str | None, title: str) -> str:
    from html import escape

    en, hi = _docs(fix)
    docs = [en] if lang == "en" else [hi] if lang == "hi" else [en, hi]
    sections = "\n<hr>\n".join(f'<section lang="{d.lang}">{d.html}</section>' for d in docs)
    footer = "" if DISCLAIMER in sections else f"<footer><p>{DISCLAIMER}</p></footer>"
    return (f'<!doctype html>\n<html lang="{lang or "en"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(title)}</title></head><body>\n{sections}\n{footer}\n</body></html>\n")


async def notice_pdf_bytes(fix: FixRow, title: str) -> bytes:
    en, hi = _docs(fix)
    return await external.notice_pdf(en, hi, title=title)


def export_json(fix_api: dict[str, Any]) -> dict[str, Any]:
    keys = ("form_title", "corrected_form", "notice_en", "notice_hi", "notice_version_hash", "rule3_coverage",
            "google_form_description", "html_snippet", "notice_id", "public_url", "disclaimer")
    out = {k: fix_api[k] for k in keys}
    out["generated_at"] = datetime.now(UTC).isoformat()
    out["fix_id"] = fix_api["id"]
    return out
