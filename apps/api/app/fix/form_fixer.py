"""Corrected-form builder: turns a CheckReport into an ordered before/after change list.

Pure and deterministic: no I/O beyond reading rule data, no dates, no LLM. Every original field
appears exactly once (kept, removed, edited, made optional or replaced), followed by additions.
Bracketed placeholders (see app.fix.added_fields) are filled later by app.fix.service.
"""

from __future__ import annotations

import re
from typing import Any

from app.fix import added_fields as A
from app.fix.fix_data import FixData, fix_data_from
from app.fix.report_view import ReportView, view_report
from app.schemas.check import CheckReport, FixAction, Necessity
from app.schemas.classify import DataType
from app.schemas.fix import CorrectedForm, FieldChange, FieldChangeKind
from app.schemas.form import FormField, InputType, NormalisedForm

NOTICE_RULES = (
    "R-NOTICE-PRESENT", "R-NOTICE-ITEMISED", "R-NOTICE-PURPOSE",
    "R-WITHDRAWAL", "R-RIGHTS-COMPLAINT", "R-LANGUAGE-OPTION",
)
CONTACT_RULES = ("R-CONTACT", "R-GRIEVANCE")
PURPOSE_RULES = ("R-FIELD-PURPOSE", "R-HIGH-RISK-FIELD")
AGE_TYPES = {DataType.date_of_birth, DataType.age_or_age_band}

_CONSENT_WORDS = re.compile(r"\b(i agree|i consent|consent|i accept|agree to)\b", re.I)
_MARKETING = re.compile(r"market|promot|offer|newsletter|advertis", re.I)
_SHARING = re.compile(r"third[- ]part|partner|sponsor", re.I)
_TRACKING = re.compile(r"track|behaviou?r|targeted|personali[sz]ed ad|advertis", re.I)
_GENERAL_CONSENT = re.compile(r"privacy|notice|personal data|terms|my (data|details|information)", re.I)


def is_consent_control(f: FormField) -> bool:
    if f.is_consent_control:
        return True
    return f.input_type in (InputType.checkbox, InputType.choice) and bool(_CONSENT_WORDS.search(f.label))


def _keep(f: FormField, **update: Any) -> FieldChange:
    base: dict[str, Any] = dict(
        kind=FieldChangeKind.keep, field_id=f.field_id, before_label=f.label, after_label=f.label,
        after_input_type=f.input_type.value, after_required=f.required, after_options=list(f.options),
        after_help_text=f.help_text, prechecked=f.prechecked,
    )
    base.update(update)
    return FieldChange(**base)


def _added(a: A.AddedField, reason: str, rule_ids: list[str], **update: Any) -> FieldChange:
    base: dict[str, Any] = dict(
        kind=FieldChangeKind.add, field_id=None, after_label=a.label, after_label_hi=a.label_hi,
        after_input_type=a.input_type.value, after_required=a.required, after_options=list(a.options),
        after_help_text=a.help_text, prechecked=False, reason_en=reason, rule_ids=rule_ids,
    )
    base.update(update)
    return FieldChange(**base)


def _with_purpose(help_text: str, purpose: str) -> str:
    stated = f"Why we ask: {purpose}"
    return f"{help_text.strip()} {stated}".strip() if help_text.strip() else stated


class _Fixer:
    def __init__(self, form: NormalisedForm, view: ReportView, data: FixData, purposes: dict[str, str]):
        self.form, self.view, self.data, self.purposes = form, view, data, purposes
        self.failed = view.failed_rules()
        self.age_q = data.age_question()

    # ---- original fields -------------------------------------------------------------------
    def original(self, f: FormField) -> list[FieldChange]:
        if "R-CHILD-TRACKING" in self.failed and _TRACKING.search(f.label) and f.input_type in (
            InputType.checkbox, InputType.choice
        ):
            return [_keep(f, kind=FieldChangeKind.remove, after_label=None, after_input_type=None,
                          after_required=None, after_options=[], after_help_text=None, prechecked=False,
                          reason_en="Children must not be tracked or shown targeted ads. Remove this opt-in.",
                          rule_ids=["R-CHILD-TRACKING"])]
        if is_consent_control(f):
            return self._consent(f)
        nec = self.view.necessity.get(f.field_id)
        nec_result = self.view.field_result(f.field_id, "R-NECESSITY")
        if nec is not None and nec_result == "fail":
            action = nec.fix.action
            if action == FixAction.keep and nec.final_necessity == Necessity.excessive:
                action = FixAction.remove
            if action == FixAction.remove:
                return [_keep(f, kind=FieldChangeKind.remove, after_label=None, after_input_type=None,
                              after_required=None, after_options=[], after_help_text=None,
                              reason_en=nec.reason_en or "Not needed for this purpose.",
                              rule_ids=["R-NECESSITY"])]
            if action == FixAction.replace:
                return [self._replace(f, nec.fix, nec.reason_en, nec.data_type)]
            if action == FixAction.make_optional:
                change = _keep(f, kind=FieldChangeKind.make_optional, after_required=False,
                               reason_en=nec.reason_en or "Make this optional.", rule_ids=["R-NECESSITY"])
                return [self._maybe_purpose(f, change)]
        change = _keep(f)
        if nec is not None and nec_result == "unclear":
            change.reason_en = "Answer the question in the report to decide whether this field is needed."
            change.rule_ids = ["R-NECESSITY"]
        elif nec_result == "check_exemption":
            change.reason_en = "Kept: an exemption may apply. Check the exemption note in the report."
            change.rule_ids = ["R-NECESSITY"]
        return [self._maybe_purpose(f, change)]

    def _replace(self, f: FormField, fix: Any, reason: str, data_type: DataType) -> FieldChange:
        label = fix.replacement_label
        if not label or data_type == DataType.date_of_birth:
            label = fix.replacement_label or self.age_q["label_en"]
            label_hi = fix.replacement_label_hi or self.age_q["label_hi"]
            input_type = fix.replacement_input_type or self.age_q["input_type"]
            options = list(fix.replacement_options) or list(self.age_q["options_en"])
        else:
            label_hi = fix.replacement_label_hi
            input_type = fix.replacement_input_type or f.input_type.value
            options = list(fix.replacement_options)
        rule_ids = ["R-NECESSITY"]
        if data_type in AGE_TYPES and "R-CHILD-CONSENT" in self.failed:
            rule_ids.append("R-CHILD-CONSENT")
        return _keep(f, kind=FieldChangeKind.replace, after_label=label, after_label_hi=label_hi,
                     after_input_type=input_type, after_options=options, after_help_text="",
                     reason_en=reason or "Replace with a less intrusive question.", rule_ids=rule_ids)

    def _maybe_purpose(self, f: FormField, change: FieldChange) -> FieldChange:
        failed = [r for r in PURPOSE_RULES if self.view.field_result(f.field_id, r) == "fail"]
        nec = self.view.necessity.get(f.field_id)
        if nec is not None and self.view.field_result(f.field_id, "R-NECESSITY") == "fail" and nec.fix.action in (
            FixAction.state_purpose, FixAction.justify
        ):
            failed.append("R-NECESSITY")
        text = (self.purposes.get(f.field_id) or "").strip()
        if not text:
            finding = self.view.field_finding(f.field_id, "R-FIELD-PURPOSE")
            text = str((finding.details or {}).get("purpose_text", "")).strip() if finding else ""
        if text and text.casefold() in (f.help_text or "").casefold():
            return change  # already stated on the form
        if not failed and not text:
            return change
        purpose = " ".join(text.split()) if text else A.PURPOSE_PLACEHOLDER
        if change.kind == FieldChangeKind.keep:
            change.kind = FieldChangeKind.edit
        change.after_help_text = _with_purpose(change.after_help_text or "", purpose)
        reason = "State why you collect this, in the help text and in the notice."
        if not text:
            reason += f" Replace the placeholder {A.PURPOSE_PLACEHOLDER} with your reason."
        change.reason_en = f"{change.reason_en} {reason}".strip()
        for r in failed or (["R-FIELD-PURPOSE"] if self.view.field_finding(f.field_id, "R-FIELD-PURPOSE") else []):
            if r not in change.rule_ids:
                change.rule_ids.append(r)
        return change

    def _consent(self, f: FormField) -> list[FieldChange]:
        if "R-CONSENT-AFFIRMATIVE" not in self.failed:
            return [_keep(f)]
        rid = ["R-CONSENT-AFFIRMATIVE"]
        options = [o for o in f.options if o.strip()]
        if len(options) > 1:  # several agreements ticked in one control: one checkbox each
            out = [_keep(f, kind=FieldChangeKind.replace, after_label=options[0], after_input_type="checkbox",
                         after_options=[], after_required=f.required, prechecked=False, rule_ids=rid,
                         reason_en="Each use needs its own unticked checkbox.")]
            for opt in options[1:]:
                out.append(FieldChange(kind=FieldChangeKind.add, after_label=opt, after_input_type="checkbox",
                                       after_required=False, prechecked=False, rule_ids=rid,
                                       reason_en="Separate, unticked checkbox for this use."))
            return out
        extras = [a for a, rx in ((A.OPTIONAL_MARKETING, _MARKETING), (A.OPTIONAL_SHARING, _SHARING))
                  if rx.search(f.label)]
        if extras:  # consent bundled with marketing/sharing: core consent + separate optional boxes
            out = [_keep(f, kind=FieldChangeKind.replace, after_label=A.CONSENT_CHECKBOX.label,
                         after_label_hi=A.CONSENT_CHECKBOX.label_hi, after_input_type="checkbox",
                         after_options=[], after_required=True, prechecked=False, rule_ids=rid,
                         reason_en="Consent was bundled with other uses. Ask for each use separately, unticked.")]
            out += [_added(a, "Separate, optional and unticked consent for this extra use.", list(rid))
                    for a in extras]
            return out
        if f.prechecked:
            return [_keep(f, kind=FieldChangeKind.edit, prechecked=False, rule_ids=rid,
                          reason_en="The consent box was pre-ticked. People must tick it themselves.")]
        return [_keep(f)]

    # ---- additions -------------------------------------------------------------------------
    def build(self) -> CorrectedForm:
        originals = sorted(self.form.fields, key=lambda x: x.position)
        changes: list[FieldChange] = []
        for f in originals:
            changes.extend(self.original(f))
        has_personal = any(self.view.is_personal(f.field_id) for f in originals)
        valid_consent = [i for i, c in enumerate(changes) if c.kind != FieldChangeKind.remove
                         and c.after_input_type in ("checkbox", "choice") and not c.prechecked
                         and c.field_id is not None and self._general_consent(c)]
        split = valid_consent[0] if valid_consent else len(changes)
        middle: list[FieldChange] = []
        child_fail = "R-CHILD-CONSENT" in self.failed
        if child_fail and not self._has_age_question(changes):
            q = self.age_q
            middle.append(FieldChange(
                kind=FieldChangeKind.add, after_label=q["label_en"], after_label_hi=q["label_hi"] or None,
                after_input_type=q["input_type"], after_required=True, after_options=q["options_en"],
                reason_en="Ask whether the person is 18 or older, so you know when a parent must consent.",
                rule_ids=["R-CHILD-CONSENT"]))
        if has_personal:
            notice_ids = [r for r in NOTICE_RULES if r in self.failed]
            middle.append(_added(A.NOTICE_BLOCK, "Link the privacy notice right before the consent box.",
                                 notice_ids))
            contact_ids = [r for r in CONTACT_RULES if r in self.failed]
            if contact_ids:
                middle.append(_added(A.CONTACT_BLOCK, "Name a person who answers questions about the data.",
                                     contact_ids))
            if "R-ERASURE-PLAN" in self.failed:
                middle.append(_added(A.DELETION_BLOCK, "Tell people when their responses will be deleted.",
                                     ["R-ERASURE-PLAN"]))
        tail: list[FieldChange] = []
        if has_personal and not valid_consent:
            ids: list[str] = [r for r in ("R-CONSENT-AFFIRMATIVE", "R-NOTICE-PRESENT") if r in self.failed]
            tail.append(_added(A.CONSENT_CHECKBOX, "One unticked consent checkbox after the notice link.", ids))
        if child_fail:
            reason = "Parent or guardian details and consent, for participants under 18."
            if not self._has_kept_type(changes, DataType.parent_guardian_details):
                tail += [_added(A.GUARDIAN_NAME, reason, ["R-CHILD-CONSENT"]),
                         _added(A.GUARDIAN_CONTACT, reason, ["R-CHILD-CONSENT"])]
            tail.append(_added(A.GUARDIAN_CONSENT, reason, ["R-CHILD-CONSENT"]))
        ordered = changes[:split] + middle + changes[split:] + tail
        for i, c in enumerate(ordered):
            c.position = i
        return CorrectedForm(title=self.form.title, changes=ordered, summary_en=_summary(ordered))

    def _field(self, field_id: str) -> FormField:
        return next(f for f in self.form.fields if f.field_id == field_id)

    def _general_consent(self, change: FieldChange) -> bool:
        """An existing consent control that can serve as the form's main consent checkbox."""
        f = self._field(change.field_id or "")
        if not is_consent_control(f):
            return False
        return change.after_label == A.CONSENT_CHECKBOX.label or bool(_GENERAL_CONSENT.search(change.after_label or ""))

    def _has_kept_type(self, changes: list[FieldChange], dt: DataType) -> bool:
        return any(c.field_id and c.kind not in (FieldChangeKind.remove, FieldChangeKind.replace)
                   and self.view.data_type(c.field_id) == dt for c in changes)

    def _has_age_question(self, changes: list[FieldChange]) -> bool:
        for c in changes:
            if c.kind == FieldChangeKind.remove or not c.field_id:
                continue
            if c.kind == FieldChangeKind.replace and c.after_label == self.age_q["label_en"]:
                return True
            if c.kind != FieldChangeKind.replace and self.view.data_type(c.field_id) in AGE_TYPES:
                return True
        return False


def _summary(changes: list[FieldChange]) -> str:
    counts = {k: sum(1 for c in changes if c.kind == k) for k in FieldChangeKind}
    parts = [f"{counts[FieldChangeKind.remove]} removed", f"{counts[FieldChangeKind.replace]} replaced",
             f"{counts[FieldChangeKind.make_optional]} made optional", f"{counts[FieldChangeKind.edit]} edited",
             f"{counts[FieldChangeKind.add]} added", f"{counts[FieldChangeKind.keep]} unchanged"]
    text = "Changes: " + ", ".join(parts) + "."
    if any(A.PURPOSE_PLACEHOLDER in (c.after_help_text or "") for c in changes):
        text += f" Replace every {A.PURPOSE_PLACEHOLDER} placeholder with your reason before publishing."
    return text


def build_corrected_form(
    form: NormalisedForm,
    report: CheckReport,
    ruleset: Any | None = None,
    *,
    field_purposes: dict[str, str] | None = None,
) -> CorrectedForm:
    """Corrected form spec: every original field (in order) plus additions, each with rule ids."""
    return _Fixer(form, view_report(report), fix_data_from(ruleset), dict(field_purposes or {})).build()
