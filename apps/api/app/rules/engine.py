"""The deterministic rule engine: CheckContext -> CheckReport (docs/ARCHITECTURE.md 3.4).

Pass/fail comes only from rules/*.yaml evaluated with app.rules.expr. Result mapping:
applies_if false -> not_applicable; check true -> pass; check false -> fail (or check_exemption
when an exemption's applies_if is true); anything UNKNOWN -> unclear (no deduction).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, Final

from app.core.config import get_settings
from app.rules.expr import UNKNOWN, ExprError, evaluate, referenced_names, unknown_names
from app.rules.form_facts import compute_form_facts, field_purpose_stated
from app.rules.loader import RuleSet, load_ruleset
from app.rules.names import PURPOSE_STATED_PREFIX
from app.rules.necessity import compute_necessity, labels_by_field
from app.rules.questions import build_open_questions
from app.rules.report import build_counts, build_field_rows, build_form_groups
from app.rules.scoring import compute_score, finding_deductions
from app.schemas.check import CheckContext, CheckReport, FieldNecessity, Finding, InfoNote, Rule
from app.schemas.classify import ALL_SIGNAL_NAMES, FieldLabel, Signal
from app.schemas.form import FormField

log = logging.getLogger(__name__)

DISCLAIMER: Final = "DPDP Lens is a compliance aid, not legal advice."
SCORE_LABEL: Final = "Readiness score (against DPDP Lens's rule list)"


def _jsonable(v: Any) -> Any:
    return "unclear" if v is UNKNOWN else v


def signal_values(signals: Mapping[str, Signal]) -> dict[str, Any]:
    """Signal name -> True / False / UNKNOWN ("unclear" and missing signals are UNKNOWN)."""
    out: dict[str, Any] = {n: UNKNOWN for n in ALL_SIGNAL_NAMES}
    for name, sig in signals.items():
        out[name] = UNKNOWN if sig.value == "unclear" else sig.value == "true"
    return out


def base_context(ctx: CheckContext, facts: dict[str, Any]) -> dict[str, Any]:
    """Expression context shared by every rule (form, signals, context, org, scan)."""
    sig = signal_values(ctx.signals)
    answers = {k: v for k, v in ctx.context_answers.items() if not k.startswith(PURPOSE_STATED_PREFIX)}
    audience = answers.get("audience_may_include_children", sig.get("audience_may_include_children", UNKNOWN))
    return {
        "form": facts,
        "signals": sig,
        "context": answers,
        "org": {"type": ctx.org_type.value},
        "scan": {"purpose": ctx.purpose.value, "audience_may_include_children": audience},
    }


def _purpose_stated(ctx: CheckContext, f: FormField, lab: FieldLabel, rs: RuleSet) -> tuple[bool, str]:
    override = ctx.context_answers.get(f"{PURPOSE_STATED_PREFIX}{f.field_id}")
    if isinstance(override, bool):
        return override, "user"
    return field_purpose_stated(ctx.form, f, lab, taxonomy=rs.taxonomy), "detected"


def field_context(f: FormField, lab: FieldLabel, nec: FieldNecessity | None, purpose_stated: bool,
                  rs: RuleSet) -> dict[str, Any]:
    info = rs.taxonomy.types.get(lab.data_type)
    final = nec.final_necessity.value if nec else "not_applicable"
    return {
        "field_id": f.field_id,
        "label": f.label,
        "data_type": lab.data_type.value,
        "is_personal_data": lab.is_personal_data,
        "input_type": f.input_type.value,
        "required": f.required,
        "is_high_risk": bool(lab.is_personal_data and info and info.high_risk),
        "matrix_necessity": nec.matrix_necessity.value if nec else "not_applicable",
        # An unanswered conditional item is UNKNOWN, so rules depending on it come out "unclear".
        "final_necessity": UNKNOWN if final == "conditional" else final,
        "purpose_stated": purpose_stated,
    }


def _outcome(rule: Rule, ectx: Mapping[str, Any]) -> tuple[str, list[str]]:
    """(result, unknown names) for one rule in one context."""
    try:
        applies = evaluate(rule.applies_if, ectx)
        if applies is False:
            return "not_applicable", []
        check = evaluate(rule.check, ectx)
    except ExprError as exc:  # rule data bug: never crash a report, never guess a pass
        log.warning("rule %s could not be evaluated: %s", rule.id, exc)
        return "unclear", []
    if check is True:
        return "pass", []
    if applies is True and check is False:
        return "fail", []
    names = unknown_names(rule.applies_if, ectx) + unknown_names(rule.check, ectx)
    return "unclear", list(dict.fromkeys(names))


def _exemption(rs: RuleSet, rule_id: str, ectx: Mapping[str, Any]) -> tuple[Any, Any]:
    """(applying exemption or None, possible exemption whose condition is unclear or None)."""
    possible = None
    for ex in rs.exemptions:
        if rule_id not in ex.affects_rules:
            continue
        try:
            v = evaluate(ex.applies_if, ectx)
        except ExprError:
            continue
        if v is True:
            return ex, None
        if v is UNKNOWN and possible is None:
            possible = ex
    return None, possible


def _fill(template: str, label: str, nec: FieldNecessity | None, lang: str) -> str:
    reason = (nec.reason_hi or nec.reason_en) if (nec and lang == "hi") else (nec.reason_en if nec else "")
    return (template.replace("{label}", label).replace("{necessity_reason_hi}", reason)
            .replace("{necessity_reason}", reason))


def _signal_details(expr_names: set[str], ctx: CheckContext, ectx: Mapping[str, Any]) -> dict[str, Any]:
    details: dict[str, Any] = {}
    sigs = {n.split(".", 1)[1] for n in expr_names if n.startswith("signals.")}
    if sigs:
        details["signals"] = {
            s: {"value": ctx.signals[s].value if s in ctx.signals else "unclear",
                "evidence": ctx.signals[s].evidence if s in ctx.signals else None} for s in sorted(sigs)
        }
    facts = {n.split(".", 1)[1] for n in expr_names if n.startswith("form.")}
    if facts:
        details["facts"] = {k: _jsonable(ectx["form"].get(k, UNKNOWN)) for k in sorted(facts)}
    return details


def make_finding(rule: Rule, ectx: Mapping[str, Any], ctx: CheckContext, rs: RuleSet, *,
                 field: FormField | None = None, nec: FieldNecessity | None = None,
                 extra: dict[str, Any] | None = None) -> Finding:
    result, unknowns = _outcome(rule, ectx)
    details: dict[str, Any] = dict(extra or {})
    details.update(_signal_details(referenced_names(rule.applies_if) | referenced_names(rule.check), ctx, ectx))
    if unknowns:
        details["unknowns"] = unknowns
    exemption_id = exemption_note = None
    if result == "fail":
        ex, possible = _exemption(rs, rule.id, ectx)
        if ex is not None:
            result, exemption_id, exemption_note = "check_exemption", ex.id, ex.note_en
            details.update(exemption_title=ex.title, exemption_note_hi=ex.note_hi,
                           exemption_refs=[r.model_dump() for r in ex.refs],
                           exemption_verified=ex.verified_by is not None)
        elif possible is not None:
            details["possible_exemption_id"] = possible.id
    if ctx.as_of is not None:
        details["in_force"] = ctx.as_of >= rule.effective_from
    label = " ".join(field.label.split()) if field else ""
    return Finding(
        rule_id=rule.id, title=rule.title, scope=rule.scope, field_id=field.field_id if field else None,
        result=result,  # type: ignore[arg-type]
        level=rule.level, refs=rule.refs,
        message_en=_fill(rule.message_en, label, nec, "en"), message_hi=_fill(rule.message_hi, label, nec, "hi"),
        message_hi_status=rule.message_hi_status, fix=rule.fix, exemption_id=exemption_id,
        exemption_note=exemption_note, verified=rule.verified_by is not None,
        effective_from=rule.effective_from, group=rule.fix.group, details=details,
    )


def _field_extra(f: FormField, lab: FieldLabel, nec: FieldNecessity | None, stated: bool, source: str,
                 ctx: CheckContext) -> dict[str, Any]:
    extra: dict[str, Any] = {"data_type": lab.data_type.value, "purpose_stated": stated, "purpose_stated_source": source}
    if nec is not None:
        extra.update(matrix_necessity=nec.matrix_necessity.value, final_necessity=nec.final_necessity.value,
                     necessity_fix=nec.fix.model_dump(mode="json"), question_en=nec.question_en,
                     question_hi=nec.question_hi, answer=nec.answer)
    if ctx.field_purposes.get(f.field_id):
        extra["user_purpose_text"] = ctx.field_purposes[f.field_id]  # feeds the fix/notice, never a pass
    return extra


def _note_finding(note: InfoNote, ectx: Mapping[str, Any]) -> Finding | None:
    try:
        applies = evaluate(note.applies_if, ectx)
    except ExprError as exc:
        log.warning("note %s could not be evaluated: %s", note.id, exc)
        return None
    if applies is False:
        return None
    details: dict[str, Any] = {"applies": "yes" if applies is True else "unclear"}
    if applies is UNKNOWN:
        details["unknowns"] = unknown_names(note.applies_if, ectx)
    return Finding(
        rule_id=note.id, title=note.title, scope="note", result="note", level="info", refs=note.refs,
        message_en=note.note_en, message_hi=note.note_hi, verified=note.verified_by is not None,
        group="notes", details=details,
    )


def run_check(ctx: CheckContext, ruleset: RuleSet | None = None) -> CheckReport:
    """Evaluate every rule on the form and build the report (score, rows, groups, notes)."""
    rs = ruleset or load_ruleset()
    labels = labels_by_field(ctx.form, ctx.labels)
    necessity = compute_necessity(ctx.form, list(labels.values()), ctx.purpose, ctx.necessity_answers, rs)
    nec_by_id = {n.field_id: n for n in necessity}
    facts = compute_form_facts(ctx.form, list(labels.values()), ctx.signals, taxonomy=rs.taxonomy)
    base = base_context(ctx, facts)
    fields = sorted(ctx.form.fields, key=lambda x: x.position)

    findings: list[Finding] = []
    by_field: dict[str, list[Finding]] = {f.field_id: [] for f in fields}
    by_group: dict[str, list[Finding]] = {}
    for f in fields:  # field rules, per field
        lab, nec = labels[f.field_id], nec_by_id.get(f.field_id)
        stated, source = _purpose_stated(ctx, f, lab, rs)
        ectx = {**base, "field": field_context(f, lab, nec, stated, rs)}
        for rule in (r for r in rs.rules if r.scope == "field"):
            finding = make_finding(rule, ectx, ctx, rs, field=f, nec=nec,
                                   extra=_field_extra(f, lab, nec, stated, source, ctx))
            findings.append(finding)
            by_field[f.field_id].append(finding)
    for rule in (r for r in rs.rules if r.scope == "form"):  # form rules, once
        anchor = next((f for f in fields if labels[f.field_id].data_type in rule.anchor_data_types), None)
        finding = make_finding(rule, base, ctx, rs, field=anchor, nec=nec_by_id.get(anchor.field_id) if anchor else None,
                               extra={"anchored_to_field": anchor.field_id} if anchor else None)
        findings.append(finding)
        if anchor is not None:
            by_field[anchor.field_id].append(finding)
        else:
            by_group.setdefault(rule.fix.group, []).append(finding)

    for finding, points in zip(findings, finding_deductions(findings), strict=True):
        finding.deduction = points
    score, breakdown = compute_score(findings)
    notes = [n for n in (_note_finding(note, base) for note in rs.notes) if n is not None]
    rows = build_field_rows(ctx.form, labels, nec_by_id, by_field)
    groups = build_form_groups(by_group)
    return CheckReport(
        score=score, score_label=SCORE_LABEL, breakdown=breakdown, findings=findings, field_rows=rows,
        form_groups=groups, notes=notes, counts=build_counts(rows, groups, findings, notes),
        necessity=necessity,
        open_questions=build_open_questions(findings, notes, necessity, ctx.signals, answered=ctx.context_answers),
        rules_version=rs.version, duties_effective_from=get_settings().dpdp_duties_effective_date,
        disclaimer=DISCLAIMER,
    )
