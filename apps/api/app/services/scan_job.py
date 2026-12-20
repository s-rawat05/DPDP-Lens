"""run_scan: queued -> scanning (parse) -> classifying -> awaiting_review.

Website scans: the parent goes to `crawled` with site info, and each form found becomes a child
scan that is classified and left in awaiting_review. Every step writes a scan_events row with a
plain message (never personal data). Parser errors end in status `error` with their user_message.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import PurePath
from typing import Any

from app.db.models import Organisation, Scan
from app.db.session import session_scope
from app.jobs.queue import take_upload
from app.schemas.form import NormalisedForm, SourceType
from app.services import external
from app.services.scans import add_event, find_or_create_form, new_scan, set_status

log = logging.getLogger(__name__)
READ_FAILED = "We couldn't read this form. Please check the link and try again."
PHOTO_FAILED = "We couldn't read this photo. Try a sharper, flatter picture."
LABEL_FAILED = "Something went wrong while labelling this form. Please try again."


def describe_classifier(classifier: str) -> str:
    if classifier == "keyword" or not classifier:
        return "offline keyword classifier"
    if classifier.startswith("llm:"):
        return f"AI ({classifier[4:]}) checked against keyword rules"
    return "AI checked against keyword rules"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _known_errors() -> tuple[type[Exception], ...]:
    errs: list[type[Exception]] = [external.parser_error()]
    try:
        errs.append(external.unsafe_url_error())
    except ImportError:
        pass
    return tuple(errs)


def _friendly(exc: Exception) -> str:
    msg = getattr(exc, "user_message", None) or str(exc)
    return msg if msg else READ_FAILED


def fail(scan_id: uuid.UUID, message: str) -> None:
    with session_scope() as s:
        scan = s.get(Scan, scan_id)
        if scan is None:
            return
        step = "classify" if scan.status == "classifying" else "scan"
        set_status(s, scan, "error", error=message)
        add_event(s, scan, step, "error", message)


def run_scan(scan_id: str) -> None:
    sid = uuid.UUID(scan_id)
    with session_scope() as s:
        scan = s.get(Scan, sid)
        if scan is None or scan.status != "queued":
            return
        source_type, url = scan.source_type, scan.source_url
        set_status(s, scan, "scanning")
        add_event(s, scan, "scan", "active", {
            "google_form": "Reading the Google Form",
            "website": "Visiting the website and looking for forms",
            "paper": "Reading the photo of your paper form",
        }.get(source_type, "Reading the form"))
    known = _known_errors()
    warnings: list[str] = []
    try:
        if source_type == SourceType.website.value:
            _run_website(sid, url or "")
            return
        llm = external.llm_client()
        if source_type == SourceType.paper.value:
            upload = take_upload(scan_id)
            if upload is None:
                fail(sid, "The uploaded file has expired. Please upload it again.")
                return
            data, filename = upload
            # Title from the form's own heading (OCR); the file name is only a fallback.
            form, warnings = external.ocr_paper(data, filename, title="", llm=llm)
            if not form.title.strip():
                form.title = PurePath(filename).stem[:120]
            del data, upload  # the original upload is not kept anywhere
        else:
            form = external.fetch_google_form(url or "")
    except known as exc:
        fail(sid, _friendly(exc))
        return
    except Exception as exc:  # noqa: BLE001 - shown to the user as a plain message
        log.error("Scan %s: parsing failed (%s)", sid, type(exc).__name__)
        fail(sid, PHOTO_FAILED if source_type == SourceType.paper.value else READ_FAILED)
        return
    classify_scan(sid, form, llm=llm, warnings=warnings)


def classify_scan(scan_id: uuid.UUID, form: NormalisedForm, *, llm: Any, warnings: list[str] | None = None,
                  carry: Any = None) -> bool:
    """Store the parsed form, label it and move the scan to awaiting_review. Returns success."""
    if not form.structure_hash:
        form = form.with_hash()
    n = len(form.fields)
    with session_scope() as s:
        scan = s.get(Scan, scan_id)
        if scan is None:
            return False
        scan.form = form.model_dump(mode="json")
        scan.title = form.title or scan.title or "Untitled form"
        scan.warnings = list(warnings or [])
        add_event(s, scan, "scan", "done", f"Found {_plural(n, 'field')}")
        set_status(s, scan, "classifying")
        add_event(s, scan, "classify", "active", "Labelling each field")
    try:
        result = external.classify(form, llm)
        try:
            suggested = external.suggest_purpose(form)
        except Exception as exc:  # noqa: BLE001 - a purpose suggestion is optional
            log.warning("Purpose suggestion failed (%s)", type(exc).__name__)
            suggested = None
    except Exception as exc:  # noqa: BLE001
        log.error("Scan %s: classification failed (%s)", scan_id, type(exc).__name__)
        fail(scan_id, LABEL_FAILED)
        return False
    with session_scope() as s:
        scan = s.get(Scan, scan_id)
        if scan is None:
            return False
        scan.labels = [lab.model_dump(mode="json") for lab in result.fields]
        scan.signals = {k: v.model_dump(mode="json") for k, v in result.signals.items()}
        scan.classifier = result.classifier
        scan.warnings = list(scan.warnings or []) + list(result.warnings)
        scan.suggested_purpose = suggested.value if suggested is not None else None
        if carry is not None:
            carry(scan)
        _update_form_row(s, scan, form)
        add_event(s, scan, "classify", "done",
                  f"Labelled {_plural(n, 'field')} ({describe_classifier(result.classifier)})")
        set_status(s, scan, "awaiting_review")
        waiting = ("Please check the questions we read from the photo, then review the labels"
                   if scan.source_type == "paper" else "Waiting for you to review the labels")
        add_event(s, scan, "check", "waiting", waiting)
    return True


def _update_form_row(s: Any, scan: Scan, form: NormalisedForm) -> None:
    from app.db.models import Form

    if scan.form_id is None:
        return
    row = s.get(Form, scan.form_id)
    if row is not None:
        row.title = form.title or row.title
        row.structure_hash = form.structure_hash
        row.last_scan_id = scan.id


def _run_website(parent_id: uuid.UUID, url: str) -> None:
    result = external.crawl_site(url)
    forms: list[NormalisedForm] = list(result.forms)
    child_ids: list[tuple[uuid.UUID, NormalisedForm]] = []
    with session_scope() as s:
        parent = s.get(Scan, parent_id)
        if parent is None:
            return
        org = s.get(Organisation, parent.org_id)
        if org is None:
            return
        parent.site = {
            "pages_visited": int(result.pages_visited),
            "privacy_links": [{"text": lk.text, "href": lk.href} for lk in result.privacy_links],
            "skipped": [str(x) for x in result.skipped][:50],
        }
        if not forms:
            message = "We didn't find any forms on this website."
            set_status(s, parent, "error", error=message)
            add_event(s, parent, "scan", "error", message)
            return
        add_event(s, parent, "scan", "done",
                  f"Visited {_plural(int(result.pages_visited), 'page')} and found {_plural(len(forms), 'form')}")
        used: set[uuid.UUID] = set()
        for i, form in enumerate(forms):
            src = form.source_url or url
            form_row = find_or_create_form(s, org, source_type="website", source_url=src, title=form.title,
                                           match_title=True, exclude=used)
            used.add(form_row.id)
            child = new_scan(s, org, source_type="website", source_url=src, purpose=parent.purpose, form=form_row,
                             parent=parent, title=form.title or f"Form {i + 1}", status="scanning")
            child_ids.append((child.id, form))
        set_status(s, parent, "classifying")
        add_event(s, parent, "classify", "active", f"Labelling the fields on {_plural(len(forms), 'form')}")
    llm = external.llm_client()
    ok = sum(1 for cid, form in child_ids if classify_scan(cid, form, llm=llm))
    with session_scope() as s:
        parent = s.get(Scan, parent_id)
        if parent is None:
            return
        add_event(s, parent, "classify", "done", f"Labelled the fields on {_plural(ok, 'form')}")
        set_status(s, parent, "crawled")
        add_event(s, parent, "check", "waiting", "Open each form to review its labels")
