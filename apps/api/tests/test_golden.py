"""Golden test: fixtures/fest_registration_form.json (SAMPLE form) must give exactly the expected flags.

(a) labels and signals given directly -> compute_necessity + run_check
(b) end to end through app.pipeline.check_form_offline (keyword classifier, no LLM)
The score is never hard-coded: it must equal the recomputation from the failed findings.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.core.config import REPO_ROOT
from app.rules.engine import run_check
from app.rules.loader import load_ruleset
from app.rules.necessity import compute_necessity
from app.rules.scoring import compute_score
from app.schemas.check import CheckContext, CheckReport, FixAction, Necessity
from app.schemas.classify import ALL_SIGNAL_NAMES, FieldLabel, Signal
from app.schemas.form import NormalisedForm

FIXTURE = REPO_ROOT / "fixtures" / "fest_registration_form.json"
TYPES = {"f1": "full_name", "f2": "email", "f3": "phone", "f4": "date_of_birth", "f5": "institution_name",
         "f6": "aadhaar_number", "f7": "non_personal", "f8": "non_personal"}
EXPECTED_FAIL_ROWS = {"f6", "f3", "f4", "group:notice", "group:contact", "group:erasure"}
POINTS = {"must": 15, "should": 8, "advisory": 3}


def _load(path: Path = FIXTURE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(report: CheckReport) -> dict[str, list[Any]]:
    rows = {r.field_id: r.findings for r in report.field_rows}
    rows.update({f"group:{g.group}": g.findings for g in report.form_groups})
    return rows


def _fails(findings: list[Any]) -> set[str]:
    return {f.rule_id for f in findings if f.result == "fail"}


def _provisions(findings: list[Any], *rule_ids: str) -> set[str]:
    return {ref.provision for f in findings if f.rule_id in rule_ids for ref in f.refs}


def _recompute(report: CheckReport) -> int:
    """Independent re-implementation of the documented formula (start 100, cap 2 for field rules, floor 0)."""
    total, seen = 0, {}
    for f in report.findings:
        if f.result != "fail":
            continue
        seen[f.rule_id] = seen.get(f.rule_id, 0) + 1
        if f.scope == "form" or seen[f.rule_id] <= 2:
            total += POINTS[f.level]
    return max(0, 100 - total)


def assert_golden(report: CheckReport, data: dict[str, Any]) -> None:
    rows = _rows(report)
    failing = {k for k, findings in rows.items() if _fails(findings)}
    assert failing == EXPECTED_FAIL_ROWS, {k: sorted(_fails(v)) for k, v in rows.items()}

    f6 = next(r for r in report.field_rows if r.field_id == "f6")
    assert "R-NECESSITY" in _fails(f6.findings) and f6.status == "remove"
    assert f6.necessity is not None and f6.necessity.fix.action == FixAction.remove
    nec6 = next(f for f in f6.findings if f.rule_id == "R-NECESSITY")
    assert nec6.details["necessity_fix"]["action"] == "remove"
    assert "Section 6(1)" in _provisions(f6.findings, "R-NECESSITY")

    assert "R-FIELD-PURPOSE" in _fails(rows["f3"])
    assert {"Section 5(1)", "Rule 3"} <= _provisions(rows["f3"], "R-FIELD-PURPOSE")
    assert next(f for f in rows["f3"] if f.rule_id == "R-FIELD-PURPOSE").fix.action == "state_field_purpose"

    assert _fails(rows["f4"]) <= {"R-CHILD-CONSENT", "R-NECESSITY"} and "R-CHILD-CONSENT" in _fails(rows["f4"])
    assert {"Section 9(1)", "Rule 10"} <= _provisions(rows["f4"], "R-CHILD-CONSENT")
    assert next(f for f in rows["f4"] if f.rule_id == "R-CHILD-CONSENT").fix.action == "add_child_consent"
    f4 = next(r for r in report.field_rows if r.field_id == "f4")
    if "R-NECESSITY" in _fails(rows["f4"]):
        assert f4.necessity is not None and f4.necessity.fix.action == FixAction.replace

    assert {"R-NOTICE-PRESENT", "R-WITHDRAWAL"} <= _fails(rows["group:notice"])
    assert "R-CONTACT" in _fails(rows["group:contact"])
    assert "R-ERASURE-PLAN" in _fails(rows["group:erasure"])
    for clean in ("group:consent", "group:children", "f1", "f2", "f5", "f7", "f8"):
        assert not _fails(rows[clean]), (clean, _fails(rows[clean]))

    for exp in data["expected_golden_rows"]:  # the fixture's own expectations
        findings = rows[exp["row"]]
        rule_ids = [exp["rule_id"], *exp.get("also_rule_ids", [])]
        assert set(rule_ids) <= _fails(findings), exp["row"]
        assert set(exp["refs"]) <= _provisions(findings, *rule_ids), exp["row"]

    assert report.counts.issues == len(EXPECTED_FAIL_ROWS)
    assert report.score == _recompute(report) == compute_score(report.findings)[0]
    assert report.disclaimer == "DPDP Lens is a compliance aid, not legal advice."


def test_golden_with_given_labels() -> None:
    data = _load()
    form = NormalisedForm.model_validate(data["form"])
    labels = [FieldLabel(field_id=k, data_type=v, is_personal_data=v != "non_personal") for k, v in TYPES.items()]
    signals = {n: Signal(name=n, value="true" if n == "audience_may_include_children" else "false")
               for n in ALL_SIGNAL_NAMES}
    nec = {n.field_id: n for n in compute_necessity(form, labels, data["purpose"], data["necessity_answers"],
                                                     load_ruleset())}
    assert nec["f6"].final_necessity == Necessity.excessive and nec["f6"].fix.action == FixAction.remove
    assert nec["f4"].fix.action == FixAction.replace
    assert nec["f3"].matrix_necessity == Necessity.conditional and nec["f3"].final_necessity == Necessity.needed
    assert all(nec[f].final_necessity == Necessity.needed for f in ("f1", "f2", "f5"))
    assert all(nec[f].final_necessity == Necessity.not_applicable for f in ("f7", "f8"))

    report = run_check(CheckContext(
        form=form, labels=labels, signals=signals, purpose=data["purpose"], org_type=data["org_type"],
        necessity_answers=data["necessity_answers"], context_answers=data["context_answers"],
    ))
    assert report.necessity == list(nec.values())
    assert_golden(report, data)


def test_golden_end_to_end_offline() -> None:
    pytest.importorskip("app.classify.service")
    from app.pipeline import check_form_offline

    data = _load()
    form = NormalisedForm.model_validate(data["form"])
    classification, report = check_form_offline(
        form, data["purpose"], data["org_type"], necessity_answers=data["necessity_answers"],
        context_answers=data["context_answers"],
    )
    got = {lab.field_id: lab.data_type.value for lab in classification.fields}
    assert got == TYPES, got
    assert_golden(report, data)
