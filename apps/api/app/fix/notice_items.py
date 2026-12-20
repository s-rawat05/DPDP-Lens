"""Itemised personal-data list for the notice, taken from the corrected form's FINAL fields.

Each item is a dict of strings: field_id ("" for added questions), label (as on the form),
label_hi (only for wording DPDP Lens wrote, e.g. the age question),
type_en / type_hi (taxonomy labels), purpose / purpose_hi and purpose_source, one of:
user (typed by the organisation), form (help text already on the form), rule (necessity reason
from purposes.yaml), fixed (wording for questions DPDP Lens added), general (the form's purpose)
or placeholder (nothing known yet: listed in missing_slots).
"""

from __future__ import annotations

from app.fix import added_fields as A
from app.fix.fix_data import FixData, PurposeInfo
from app.fix.form_fixer import is_consent_control
from app.fix.report_view import ReportView
from app.schemas.check import Necessity
from app.schemas.classify import DataType
from app.schemas.fix import CorrectedForm, FieldChange, FieldChangeKind
from app.schemas.form import NormalisedForm


def item_slot(item: dict[str, str], index: int) -> str:
    """Stable slot name for an item's purpose, e.g. data_items.f3.purpose."""
    return f"data_items.{item.get('field_id') or index}.purpose"


def _item(label: str, dt: DataType | str, data: FixData, purpose: tuple[str, str, str], fid: str = "",
          label_hi: str = "") -> dict[str, str]:
    en, hi, source = purpose
    return {
        "field_id": fid, "label": " ".join(label.split()), "label_hi": " ".join(label_hi.split()),
        "data_type": str(dt),
        "type_en": data.type_label(str(dt), "en"), "type_hi": data.type_label(str(dt), "hi"),
        "purpose": en, "purpose_hi": hi, "purpose_source": source,
    }


def _general(info: PurposeInfo | None) -> tuple[str, str, str]:
    if info is None or info.key == "other":
        return ("For the purpose described below.", "नीचे बताए गए उद्देश्य के लिए।", "general")
    hi = f"{info.label_hi} के लिए।" if info.label_hi else ""
    return (f"For {info.label_en.lower()}.", hi, "general")


def _purpose_for(change: FieldChange, form: NormalisedForm, view: ReportView, data: FixData,
                 field_purposes: dict[str, str], info: PurposeInfo | None) -> tuple[str, str, str]:
    fid = change.field_id or ""
    user = " ".join((field_purposes.get(fid) or "").split())
    if user:
        return (user, user, "user")
    if change.kind == FieldChangeKind.replace and change.after_label == data.age_question()["label_en"]:
        return (A.AGE_PURPOSE_EN, A.AGE_PURPOSE_HI, "fixed")
    if any(view.field_result(fid, r) == "fail" for r in ("R-FIELD-PURPOSE", "R-HIGH-RISK-FIELD")):
        return (A.PURPOSE_PLACEHOLDER, A.PURPOSE_PLACEHOLDER_HI, "placeholder")
    field = next((f for f in form.fields if f.field_id == fid), None)
    if field is not None and field.help_text.strip() and view.field_result(fid, "R-FIELD-PURPOSE") == "pass":
        text = " ".join(field.help_text.split())
        return (text, text, "form")
    nec = view.necessity.get(fid)
    if nec is not None and nec.final_necessity == Necessity.needed and nec.reason_en.strip():
        hi = nec.reason_hi.strip() or data.hindi_for(nec.reason_en) or ""
        return (" ".join(nec.reason_en.split()), hi, "rule")
    return _general(info)


def final_data_items(form: NormalisedForm, view: ReportView, corrected: CorrectedForm, data: FixData,
                     field_purposes: dict[str, str], info: PurposeInfo | None) -> list[dict[str, str]]:
    age_label = data.age_question()["label_en"]
    consent_ids = {f.field_id for f in form.fields if is_consent_control(f)}
    items: list[dict[str, str]] = []
    for change in corrected.changes:
        if change.kind == FieldChangeKind.remove or not change.after_label:
            continue
        if change.field_id:
            if change.field_id in consent_ids or change.after_label == A.CONSENT_CHECKBOX.label:
                continue
            if not view.is_personal(change.field_id):
                continue
            dt = view.data_type(change.field_id) or DataType.other_personal
            if change.kind == FieldChangeKind.replace and (change.after_label == age_label
                                                           or dt == DataType.date_of_birth):
                dt = DataType.age_or_age_band
            purpose = _purpose_for(change, form, view, data, field_purposes, info)
            label_hi = (change.after_label_hi or "") if change.kind == FieldChangeKind.replace else ""
            items.append(_item(change.after_label, dt, data, purpose, change.field_id, label_hi))
            continue
        spec = A.ADDED_BY_LABEL.get(change.after_label)
        if spec is not None and spec.data_type is not None:
            items.append(_item(spec.label, spec.data_type, data, (spec.purpose_en, spec.purpose_hi, "fixed"),
                               label_hi=spec.label_hi))
        elif change.after_label == age_label:
            items.append(_item(age_label, DataType.age_or_age_band, data,
                               (A.AGE_PURPOSE_EN, A.AGE_PURPOSE_HI, "fixed"), label_hi=change.after_label_hi or ""))
    return items
