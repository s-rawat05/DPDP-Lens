"""ScanDetail: the review screen's data (fields with labels + necessity, signals, context questions)."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Form, Scan
from app.schemas.check import FieldNecessity, Purpose
from app.schemas.classify import DataType, FieldLabel, LabelSource, Signal
from app.schemas.form import InputType, NormalisedForm
from app.services import external
from app.services.scans import (
    children_of,
    event_to_api,
    latest_fix_for_report,
    latest_reports,
    scan_events,
    scan_summary,
)

log = logging.getLogger(__name__)
PURPOSE_STATED_PREFIX = "purpose_stated:"  # context_answers key convention shared with the rules engine

CONTEXT_TEXT = {
    "audience_may_include_children": (
        "Could anyone under 18 fill in this form?",
        "क्या 18 वर्ष से कम आयु का कोई व्यक्ति यह फ़ॉर्म भर सकता है?",
    ),
    "responses_digitised": (
        "Will you type these answers into a computer, spreadsheet or app?",
        "क्या आप इन उत्तरों को कंप्यूटर, स्प्रेडशीट या ऐप में दर्ज करेंगे?",
    ),
    "upload_safeguards_confirmed": (
        "Are uploaded files stored securely, with access limited to the people who need them?",
        "क्या अपलोड की गई फ़ाइलें सुरक्षित रूप से रखी जाती हैं और केवल ज़रूरी लोग ही उन्हें देख सकते हैं?",
    ),
}


def load_form(scan: Scan) -> NormalisedForm | None:
    return NormalisedForm.model_validate(scan.form) if scan.form else None


def load_labels(scan: Scan) -> list[FieldLabel]:
    return [FieldLabel.model_validate(x) for x in (scan.labels or [])]


def load_signals(scan: Scan) -> dict[str, Signal]:
    return {k: Signal.model_validate(v) for k, v in (scan.signals or {}).items()}


def default_label(field_id: str) -> FieldLabel:
    return FieldLabel(field_id=field_id, data_type=DataType.other_personal, is_personal_data=True,
                      confidence=0.0, reason="Not labelled yet", label_source=LabelSource.keyword)


def labels_for_form(form: NormalisedForm, labels: list[FieldLabel]) -> list[FieldLabel]:
    """One label per form field, in form order (missing labels default to other_personal)."""
    by_id = {lab.field_id: lab for lab in labels}
    return [by_id.get(f.field_id) or default_label(f.field_id) for f in form.fields]


def purpose_for(scan: Scan) -> Purpose:
    return Purpose(scan.purpose or scan.suggested_purpose or Purpose.other.value)


def necessity_map(scan: Scan, form: NormalisedForm, labels: list[FieldLabel]) -> dict[str, FieldNecessity]:
    answers = {k: bool(v) for k, v in (scan.necessity_answers or {}).items() if v is not None}
    try:
        items = external.necessity(form, labels, purpose_for(scan), answers)
    except ImportError:
        return {}
    except Exception as exc:  # noqa: BLE001 - review screen still works without necessity
        log.warning("Necessity computation failed (%s)", type(exc).__name__)
        return {}
    return {n.field_id: n for n in items}


def purpose_stated(scan: Scan, form: NormalisedForm, field: Any, label: FieldLabel) -> bool:
    override = (scan.context_answers or {}).get(PURPOSE_STATED_PREFIX + field.field_id)
    if override is not None:
        return bool(override)
    try:
        return external.field_purpose_stated(form, field, label)
    except Exception:  # noqa: BLE001 - ImportError or detector failure: not detected
        return False


def review_fields(scan: Scan, form: NormalisedForm) -> list[dict[str, Any]]:
    labels = labels_for_form(form, load_labels(scan))
    nec = necessity_map(scan, form, labels)
    purposes = scan.field_purposes or {}
    out = []
    for field, label in sorted(zip(form.fields, labels, strict=True), key=lambda p: p[0].position):
        n = nec.get(field.field_id)
        out.append({
            **field.model_dump(mode="json"),
            "data_type": label.data_type.value,
            "is_personal_data": label.is_personal_data,
            "confidence": label.confidence,
            "reason": label.reason,
            "label_source": label.label_source.value,
            "necessity": n.model_dump(mode="json") if n else None,
            "purpose_text": str(purposes.get(field.field_id, "")),
            "purpose_stated": purpose_stated(scan, form, field, label),
        })
    return out


def _signal_bool(signals: dict[str, Any], name: str) -> bool | None:
    value = (signals.get(name) or {}).get("value")
    return {"true": True, "false": False}.get(str(value)) if value is not None else None


def context_questions(scan: Scan, form: NormalisedForm | None) -> list[dict[str, Any]]:
    answers = scan.context_answers or {}
    keys = ["audience_may_include_children"]
    if scan.source_type == "paper":
        keys.append("responses_digitised")
    if form is not None and any(f.input_type == InputType.file_upload for f in form.fields):
        keys.append("upload_safeguards_confirmed")
    out = []
    for key in keys:
        en, hi = CONTEXT_TEXT[key]
        suggested = _signal_bool(scan.signals or {}, key) if key == "audience_may_include_children" else None
        answer = answers.get(key)
        out.append({"key": key, "question_en": en, "question_hi": hi,
                    "answer": bool(answer) if answer is not None else None, "suggested": suggested})
    return out


def scan_detail(session: Session, scan: Scan) -> dict[str, Any]:
    reports = latest_reports(session, [scan.id])
    report = reports.get(scan.id)
    fix = latest_fix_for_report(session, report.id if report else None)
    form = load_form(scan)
    kids = children_of(session, scan)
    kid_reports = latest_reports(session, [k.id for k in kids])
    form_row = session.get(Form, scan.form_id) if scan.form_id else None
    return {
        **scan_summary(scan, report),
        "org_type": scan.org_type,
        "suggested_purpose": scan.suggested_purpose,
        "error": scan.error,
        "form": form.model_dump(mode="json") if form else None,
        "fields": review_fields(scan, form) if form else [],
        "signals": scan.signals or {},
        "context_questions": context_questions(scan, form),
        "children": [scan_summary(k, kid_reports.get(k.id)) for k in kids],
        "site": scan.site,
        "events": [event_to_api(e) for e in scan_events(session, scan.id)],
        "classifier": scan.classifier or "",
        "warnings": list(scan.warnings or []),
        "fix_id": str(fix.id) if fix else None,
        "monitor_enabled": bool(form_row.monitor_enabled) if form_row else False,
        "sample": scan.sample,
    }
