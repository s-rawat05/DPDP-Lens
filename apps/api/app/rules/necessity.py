"""Necessity of each field for the chosen purpose (Section 6(1)): rules/purposes.yaml + user answers.

The result is fully deterministic: matrix entry (or default) -> optional group adjustment ->
the user's yes/no answer for conditional items. An LLM never decides necessity.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.rules.loader import RuleSet
from app.schemas.check import FieldNecessity, FixAction, Necessity, Purpose, SuggestedFieldFix
from app.schemas.classify import DataType, FieldLabel, LabelSource
from app.schemas.form import FormField, NormalisedForm

log = logging.getLogger(__name__)

ANSWERED_YES_EN = "You said this is needed for {purpose}."
ANSWERED_YES_HI = "आपने बताया कि {purpose} के लिए यह आवश्यक है।"
UNANSWERED_EN = "Only needed in some cases. Answer the question to decide."
UNANSWERED_HI = "केवल कुछ मामलों में आवश्यक। निर्णय के लिए प्रश्न का उत्तर दें।"
NOT_PERSONAL_EN = "Not personal data."
NOT_PERSONAL_HI = "व्यक्तिगत डेटा नहीं।"


def labels_by_field(form: NormalisedForm, labels: list[FieldLabel]) -> dict[str, FieldLabel]:
    """Label per field_id; a field without a label is treated as non-personal (and logged by id only)."""
    by_id = {lab.field_id: lab for lab in labels}
    out: dict[str, FieldLabel] = {}
    for f in form.fields:
        lab = by_id.get(f.field_id)
        if lab is None:
            log.warning("field %s has no label; treating it as non-personal", f.field_id)
            lab = FieldLabel(field_id=f.field_id, data_type=DataType.non_personal, is_personal_data=False,
                             label_source=LabelSource.keyword)
        out[f.field_id] = lab
    return out


class _Text:
    """Fills {label} and {purpose} in purposes.yaml strings."""

    def __init__(self, label: str, purpose_en: str, purpose_hi: str) -> None:
        self.label, self.purpose_en, self.purpose_hi = label, purpose_en, purpose_hi

    def en(self, s: Any) -> str:
        return str(s or "").replace("{label}", self.label).replace("{purpose}", self.purpose_en)

    def hi(self, s: Any) -> str:
        return str(s or "").replace("{label}", self.label).replace("{purpose}", self.purpose_hi)


def _fix_from(spec: Mapping[str, Any], data: Mapping[str, Any], t: _Text) -> SuggestedFieldFix:
    rep = spec.get("replacement")
    if isinstance(rep, str):  # e.g. "age_question" -> top-level definition
        rep = data.get(rep)
    rep = rep if isinstance(rep, Mapping) else {}
    return SuggestedFieldFix(
        action=FixAction(spec["action"]),
        replacement_label=rep.get("label_en"),
        replacement_label_hi=rep.get("label_hi"),
        replacement_input_type=rep.get("input_type"),
        replacement_options=[str(o) for o in rep.get("options_en") or []],
        note_en=t.en(spec.get("reason_en")),
    )


def _resolve(
    f: FormField, lab: FieldLabel, spec: Mapping[str, Any], answer: bool | None, data: Mapping[str, Any],
    t: _Text, high_risk: bool,
) -> FieldNecessity:
    nec = Necessity(spec["necessity"])
    base: dict[str, Any] = {
        "field_id": f.field_id, "data_type": lab.data_type, "matrix_necessity": nec, "is_high_risk": high_risk,
    }
    if nec == Necessity.needed:
        return FieldNecessity(**base, final_necessity=Necessity.needed, reason_en=t.en(spec.get("reason_en")),
                              reason_hi=t.hi(spec.get("reason_hi")))
    if nec == Necessity.excessive:
        return FieldNecessity(**base, final_necessity=Necessity.excessive, reason_en=t.en(spec.get("reason_en")),
                              reason_hi=t.hi(spec.get("reason_hi")), fix=_fix_from(spec, data, t))
    question: dict[str, Any] = {"question_en": t.en(spec.get("question_en")), "question_hi": t.hi(spec.get("question_hi")) or None}
    if answer is True:
        return FieldNecessity(**base, **question, answer=True, final_necessity=Necessity.needed,
                              reason_en=t.en(ANSWERED_YES_EN), reason_hi=t.hi(ANSWERED_YES_HI))
    if answer is False:
        if_no = spec["if_no"]
        return FieldNecessity(**base, **question, answer=False, final_necessity=Necessity.excessive,
                              reason_en=t.en(if_no.get("reason_en")), reason_hi=t.hi(if_no.get("reason_hi")),
                              fix=_fix_from(if_no, data, t))
    return FieldNecessity(**base, **question, final_necessity=Necessity.conditional,
                          reason_en=UNANSWERED_EN, reason_hi=UNANSWERED_HI)


def compute_necessity(
    form: NormalisedForm,
    labels: list[FieldLabel],
    purpose: Purpose | str,
    answers: Mapping[str, bool] | None,
    ruleset: RuleSet,
) -> list[FieldNecessity]:
    """One FieldNecessity per field, in form order (non-personal fields -> not_applicable)."""
    data = ruleset.purposes
    pkey = Purpose(purpose).value
    pdata = data["purposes"].get(pkey) or {}
    matrix: Mapping[str, Any] = pdata.get("matrix") or {}
    defaults = data.get("defaults") or {}
    groups: Mapping[str, list[str]] = data.get("groups") or {}
    purpose_en = str(pdata.get("label_en") or pkey.replace("_", " ")).lower()
    purpose_hi = str(pdata.get("label_hi") or purpose_en)
    answers = answers or {}
    by_id = labels_by_field(form, labels)

    seen_types: set[str] = set()  # data types of personal fields earlier in the form
    out: list[FieldNecessity] = []
    for f in sorted(form.fields, key=lambda x: x.position):
        lab = by_id[f.field_id]
        if not lab.is_personal_data:
            out.append(FieldNecessity(
                field_id=f.field_id, data_type=lab.data_type, matrix_necessity=Necessity.not_applicable,
                final_necessity=Necessity.not_applicable, reason_en=NOT_PERSONAL_EN, reason_hi=NOT_PERSONAL_HI,
            ))
            continue
        info = ruleset.taxonomy.types.get(lab.data_type)
        high_risk = bool(info and info.high_risk)
        spec: Mapping[str, Any] | None = matrix.get(lab.data_type.value)
        if spec is None:
            spec = defaults["high_risk"] if high_risk else defaults["personal"]
        group = spec.get("group")
        if group and "when_group_satisfied" in spec and seen_types.intersection(groups.get(group) or []):
            spec = spec["when_group_satisfied"]
        t = _Text(" ".join(f.label.split()), purpose_en, purpose_hi)
        answer = answers.get(f.field_id)
        out.append(_resolve(f, lab, spec, answer if isinstance(answer, bool) else None, data, t, high_risk))
        seen_types.add(lab.data_type.value)
    return out
