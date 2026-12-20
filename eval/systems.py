"""Run DPDP Lens (or a baseline) on one labelled form and turn its report into (row, rule_id) pairs.

Systems (docs/SPEC.md section 12):
* keyword        - app.pipeline.check_form_offline: keyword classifier + detectors + rule engine
* keyword+gold   - same signals, field labels replaced by the gold labels (simulates user corrections)
* llm / llm+gold - app.classify.service.classify_form with the configured LLM, then the engine
Rows: field rules -> field_id; form rules -> "group:<fix.group>" (also when the report anchors a form
rule to a field, e.g. R-CHILD-CONSENT on the date-of-birth row), so a labelling change does not move it.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.rules.engine import run_check
from app.rules.loader import RuleSet
from app.schemas.check import CheckContext, CheckReport, Finding
from app.schemas.classify import ClassificationResult, DataType, FieldLabel, LabelSource
from eval.dataset import GROUP_PREFIX, GoldIssue, LabelledForm
from eval.metrics import Pair

if TYPE_CHECKING:
    from app.llm.client import LLMClient

FLAG = "fail"
EXEMPT = "check_exemption"
PURPOSE_RULES = ("R-FIELD-PURPOSE", "R-HIGH-RISK-FIELD")


@dataclass
class SystemRun:
    system: str
    form_id: str
    labels: dict[str, str]  # field_id -> predicted data type (after corrections, if any)
    report: CheckReport | None
    seconds: float = 0.0  # classify + check, measured
    error: str = ""  # exception class name only (never form content)
    warnings: list[str] = field(default_factory=list)


def canonical_row(rule_id: str, row: str, rs: RuleSet) -> str:
    """Form-scope rules are compared at their group, whatever row they were written or shown on."""
    try:
        rule = rs.rule(rule_id)
    except KeyError:
        return row
    return f"{GROUP_PREFIX}{rule.fix.group}" if rule.scope == "form" else row


def finding_row(f: Finding) -> str:
    return (f.field_id or "") if f.scope == "field" else f"{GROUP_PREFIX}{f.group}"


def pairs_with_result(report: CheckReport | None, result: str) -> set[Pair]:
    if report is None:
        return set()
    return {(finding_row(f), f.rule_id) for f in report.findings if f.result == result and f.scope != "note"}


def gold_pairs(issues: list[GoldIssue], rs: RuleSet) -> set[Pair]:
    return {(canonical_row(i.rule_id, i.row, rs), i.rule_id) for i in issues}


def finding_at(report: CheckReport | None, row: str, rule_id: str) -> Finding | None:
    if report is None:
        return None
    return next((f for f in report.findings if f.rule_id == rule_id and finding_row(f) == row), None)


def context_for(lf: LabelledForm, labels: list[FieldLabel], classification: ClassificationResult) -> CheckContext:
    return CheckContext(
        form=lf.form, labels=labels, signals=classification.signals, purpose=lf.purpose, org_type=lf.org_type,
        necessity_answers=dict(lf.necessity_answers), context_answers=dict(lf.context_answers),
        field_purposes=dict(lf.field_purposes),
    )


def gold_labels(lf: LabelledForm, rs: RuleSet) -> list[FieldLabel]:
    out = []
    for fid, dt in lf.gold_types.items():
        info = rs.taxonomy.types.get(dt)
        personal = bool(info.personal) if info is not None else dt != DataType.non_personal
        out.append(FieldLabel(field_id=fid, data_type=dt, is_personal_data=personal, confidence=1.0,
                              reason="Gold label (evaluation).", label_source=LabelSource.user))
    return out


def _label_map(classification: ClassificationResult) -> dict[str, str]:
    return {lab.field_id: lab.data_type.value for lab in classification.fields}


def run_keyword(lf: LabelledForm) -> tuple[SystemRun, ClassificationResult | None]:
    """The offline pipeline exactly as the product exposes it (keyword classifier + engine), timed."""
    from app.pipeline import check_form_offline

    start = time.perf_counter()
    try:
        classification, report = check_form_offline(
            lf.form, lf.purpose, lf.org_type, necessity_answers=lf.necessity_answers,
            context_answers=lf.context_answers, field_purposes=lf.field_purposes,
        )
    except Exception as exc:  # a crash on one form must not stop the evaluation
        return SystemRun("keyword", lf.id, {}, None, time.perf_counter() - start, type(exc).__name__), None
    seconds = time.perf_counter() - start
    return SystemRun("keyword", lf.id, _label_map(classification), report, seconds,
                     warnings=list(classification.warnings)), classification


def run_llm(lf: LabelledForm, llm: LLMClient) -> tuple[SystemRun, ClassificationResult | None]:
    """LLM labeller merged with the keyword detectors (the product's online path), then the engine."""
    from app.classify.service import classify_form

    start = time.perf_counter()
    try:
        classification = classify_form(lf.form, llm=llm)
        report = run_check(context_for(lf, classification.fields, classification))
    except Exception as exc:
        return SystemRun("llm", lf.id, {}, None, time.perf_counter() - start, type(exc).__name__), None
    seconds = time.perf_counter() - start
    return SystemRun("llm", lf.id, _label_map(classification), report, seconds,
                     warnings=list(classification.warnings)), classification


def run_with_gold_labels(lf: LabelledForm, base: ClassificationResult | None, system: str, rs: RuleSet) -> SystemRun:
    """Same signals as `base`, every field label replaced by the gold label (user corrections)."""
    labels = gold_labels(lf, rs)
    if base is None:
        return SystemRun(system, lf.id, {}, None, 0.0, "base run failed")
    start = time.perf_counter()
    try:
        report = run_check(context_for(lf, labels, base), rs)
    except Exception as exc:
        return SystemRun(system, lf.id, {}, None, time.perf_counter() - start, type(exc).__name__)
    return SystemRun(system, lf.id, {lab.field_id: lab.data_type.value for lab in labels}, report,
                     time.perf_counter() - start)


def describe_finding(f: Finding | None, evidence_chars: int = 60) -> str:
    """Short, plain description of why the engine gave this result (signals, facts, necessity)."""
    if f is None:
        return "no finding for this row"
    parts = [f"engine result: {f.result}"]
    d: dict[str, Any] = f.details or {}
    if f.exemption_id:
        parts.append(f"downgraded by exemption {f.exemption_id}")
    for name, sig in (d.get("signals") or {}).items():
        ev = sig.get("evidence")
        quote = f" (evidence: \"{' '.join(str(ev).split())[:evidence_chars]}\")" if ev else ""
        parts.append(f"signal {name}={sig.get('value')}{quote}")
    for name, value in (d.get("facts") or {}).items():
        if name != "has_personal_data":  # the applicability condition of most rules: not informative
            parts.append(f"fact {name}={value}")
    if "final_necessity" in d:
        parts.append(f"necessity: matrix {d.get('matrix_necessity')}, final {d.get('final_necessity')}")
    if "purpose_stated" in d and f.rule_id in PURPOSE_RULES:
        stated = d["purpose_stated"]
        parts.append(f"purpose_stated={stated}" + ("" if stated else " (no purpose wording recognised for this field)"))
    if d.get("unknowns"):
        parts.append("unknown: " + ", ".join(map(str, d["unknowns"])))
    return "; ".join(parts)
