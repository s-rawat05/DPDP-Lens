"""PATCH logic for the review step: labels, answers, purpose, context answers, signal overrides
and the paper-form edit step. JSONB values are always replaced (never mutated in place)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException

from app.api.models_scan import PatchFieldBody, PatchScanBody
from app.db.models import Scan
from app.schemas.classify import ALL_SIGNAL_NAMES, DataType, FieldLabel, LabelSource
from app.schemas.form import FormField, NormalisedForm
from app.services import external
from app.services.review import PURPOSE_STATED_PREFIX, default_label, labels_for_form, load_form, load_labels
from app.services.scans import EDITABLE, STILL_RUNNING, now_utc

log = logging.getLogger(__name__)
PAPER_ONLY = "You can only edit the questions of a paper form. For links, change the form and re-scan it."


def ensure_editable(scan: Scan) -> NormalisedForm:
    if scan.status == "crawled":
        raise HTTPException(status_code=400, detail="Open one of the forms found on this website to review it.")
    if scan.status == "error":
        raise HTTPException(status_code=409, detail="This scan failed. Please re-scan the form.")
    if scan.status not in EDITABLE:
        raise HTTPException(status_code=409, detail=STILL_RUNNING)
    form = load_form(scan)
    if form is None:
        raise HTTPException(status_code=409, detail=STILL_RUNNING)
    return form


def _mark_changed(scan: Scan) -> None:
    scan.updated_at = now_utc()
    if scan.status in ("checked", "fixed"):
        scan.status = "awaiting_review"  # the last report no longer matches the reviewed labels


def _keyword_label(field: FormField) -> FieldLabel:
    try:
        return external.classify_one_field(field)
    except Exception as exc:  # noqa: BLE001 - ImportError or classifier failure
        log.warning("Keyword label for an edited field failed (%s)", type(exc).__name__)
        return default_label(field.field_id)


def _is_personal(data_type: DataType) -> bool:
    try:
        info = external.taxonomy().types.get(data_type)
        if info is not None:
            return bool(info.personal)
    except Exception as exc:  # noqa: BLE001 - fall back to "anything but non_personal is personal"
        log.debug("Taxonomy lookup failed (%s)", type(exc).__name__)
    return data_type != DataType.non_personal


def _store_form(scan: Scan, form: NormalisedForm, labels: list[FieldLabel]) -> None:
    form = form.with_hash()
    scan.form = form.model_dump(mode="json")
    scan.labels = [lab.model_dump(mode="json") for lab in labels]


def _next_field_id(form: NormalisedForm) -> str:
    existing = {f.field_id for f in form.fields}
    n = len(form.fields) + 1
    while f"p{n}" in existing:
        n += 1
    return f"p{n}"


def _drop_field_keys(scan: Scan, field_id: str) -> None:
    scan.necessity_answers = {k: v for k, v in (scan.necessity_answers or {}).items() if k != field_id}
    scan.field_purposes = {k: v for k, v in (scan.field_purposes or {}).items() if k != field_id}
    scan.context_answers = {k: v for k, v in (scan.context_answers or {}).items()
                            if k != PURPOSE_STATED_PREFIX + field_id}


def patch_scan(scan: Scan, body: PatchScanBody) -> None:
    form = ensure_editable(scan)
    fields_set = body.model_fields_set
    if "purpose" in fields_set and body.purpose is not None:
        scan.purpose = body.purpose.value
    if body.context_answers:
        answers: dict[str, Any] = dict(scan.context_answers or {})
        for key, answer in body.context_answers.items():
            if answer is None:
                answers.pop(key, None)
            else:
                answers[key] = bool(answer)
        scan.context_answers = answers
    if body.signal_overrides:
        signals = dict(scan.signals or {})
        for name, override in body.signal_overrides.items():
            if name not in ALL_SIGNAL_NAMES and name not in signals:
                raise HTTPException(status_code=400, detail="That form signal doesn't exist.")
            current = dict(signals.get(name) or {"name": name, "evidence": None, "llm_value": None,
                                                  "keyword_value": None, "note": ""})
            current.update({"name": name, "value": override, "source": "user"})
            signals[name] = current
        scan.signals = signals
    if body.add_field is not None or body.remove_field_id is not None:
        if scan.source_type != "paper":
            raise HTTPException(status_code=400, detail=PAPER_ONLY)
        labels = labels_for_form(form, load_labels(scan))
        if body.remove_field_id is not None:
            if all(f.field_id != body.remove_field_id for f in form.fields):
                raise HTTPException(status_code=404, detail="We couldn't find that field.")
            keep = [(f, lab) for f, lab in zip(form.fields, labels, strict=True) if f.field_id != body.remove_field_id]
            form.fields = [f for f, _ in keep]
            labels = [lab for _, lab in keep]
            _drop_field_keys(scan, body.remove_field_id)
        if body.add_field is not None:
            position = max((f.position for f in form.fields), default=-1) + 1
            field = FormField(field_id=_next_field_id(form), position=position, label=body.add_field.label.strip(),
                              input_type=body.add_field.input_type)
            form.fields.append(field)
            labels.append(_keyword_label(field))
        _store_form(scan, form, labels)
    _mark_changed(scan)


def patch_field(scan: Scan, field_id: str, body: PatchFieldBody) -> None:
    form = ensure_editable(scan)
    idx = next((i for i, f in enumerate(form.fields) if f.field_id == field_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="We couldn't find that field.")
    fields_set = body.model_fields_set
    labels = labels_for_form(form, load_labels(scan))
    label = labels[idx]
    form_changed = False
    if "label" in fields_set and body.label is not None:
        if scan.source_type != "paper":
            raise HTTPException(status_code=400, detail=PAPER_ONLY)
        form.fields[idx].label = body.label.strip()
        form_changed = True
        if label.label_source != LabelSource.user and body.data_type is None:
            label = _keyword_label(form.fields[idx])
    if "data_type" in fields_set and body.data_type is not None:
        personal = body.is_personal_data if body.is_personal_data is not None else _is_personal(body.data_type)
        label = label.model_copy(update={"data_type": body.data_type, "is_personal_data": personal,
                                         "label_source": LabelSource.user, "confidence": 1.0,
                                         "reason": "Set by you in the review step"})
    elif "is_personal_data" in fields_set and body.is_personal_data is not None:
        label = label.model_copy(update={"is_personal_data": body.is_personal_data,
                                         "label_source": LabelSource.user})
    labels[idx] = label
    if form_changed:
        _store_form(scan, form, labels)
    else:
        scan.labels = [lab.model_dump(mode="json") for lab in labels]
    if "answer" in fields_set:
        answers = dict(scan.necessity_answers or {})
        if body.answer is None:
            answers.pop(field_id, None)
        else:
            answers[field_id] = bool(body.answer)
        scan.necessity_answers = answers
    if "purpose_text" in fields_set:
        purposes = dict(scan.field_purposes or {})
        text = (body.purpose_text or "").strip()
        if text:
            purposes[field_id] = text
        else:
            purposes.pop(field_id, None)
        scan.field_purposes = purposes
    if "purpose_stated" in fields_set:
        ctx = dict(scan.context_answers or {})
        key = PURPOSE_STATED_PREFIX + field_id
        if body.purpose_stated is None:
            ctx.pop(key, None)
        else:
            ctx[key] = bool(body.purpose_stated)
        scan.context_answers = ctx
    _mark_changed(scan)
