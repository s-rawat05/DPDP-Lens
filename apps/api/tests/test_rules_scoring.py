"""Tests for app.rules.scoring (per-rule deductions, field-rule cap, floor)."""

from __future__ import annotations

from app.rules.scoring import FIELD_RULE_CAP, POINTS, compute_score, finding_deductions
from app.schemas.check import Finding


def mk(rule_id: str, result: str = "fail", level: str = "must", scope: str = "form", field_id: str | None = None,
       ) -> Finding:
    return Finding(rule_id=rule_id, title=rule_id, scope=scope, field_id=field_id, result=result,  # type: ignore[arg-type]
                   level=level, refs=[], message_en="")  # type: ignore[arg-type]


def test_points_and_cap_constants() -> None:
    assert POINTS == {"must": 15, "should": 8, "advisory": 3}
    assert FIELD_RULE_CAP == 2


def test_one_deduction_per_failed_form_rule() -> None:
    score, lines = compute_score([mk("A"), mk("B", level="should"), mk("C", level="advisory")])
    assert score == 100 - 15 - 8 - 3
    assert [(x.rule_id, x.failures, x.counted, x.deduction) for x in lines] == [
        ("A", 1, 1, 15), ("B", 1, 1, 8), ("C", 1, 1, 3)]


def test_field_rule_capped_at_two() -> None:
    findings = [mk("R-NECESSITY", scope="field", field_id=f"f{i}") for i in range(4)]
    assert finding_deductions(findings) == [15, 15, 0, 0]
    score, lines = compute_score(findings)
    assert score == 70
    assert (lines[0].failures, lines[0].counted, lines[0].deduction) == (4, 2, 30)


def test_cap_is_per_rule() -> None:
    findings = [mk("R-X", scope="field", field_id="a"), mk("R-Y", scope="field", field_id="a", level="advisory"),
                mk("R-X", scope="field", field_id="b"), mk("R-X", scope="field", field_id="c"),
                mk("R-Y", scope="field", field_id="b", level="advisory")]
    score, lines = compute_score(findings)
    assert score == 100 - 30 - 6
    assert {x.rule_id: x.deduction for x in lines} == {"R-X": 30, "R-Y": 6}


def test_non_failures_never_deduct() -> None:
    findings = [mk("A", result=r) for r in ("pass", "unclear", "check_exemption", "not_applicable", "note")]
    findings.append(mk("N", result="note", level="info"))
    assert compute_score(findings) == (100, [])
    assert finding_deductions(findings) == [0] * len(findings)


def test_floor_is_zero() -> None:
    score, lines = compute_score([mk(f"R-{i}") for i in range(10)])
    assert score == 0
    assert sum(x.deduction for x in lines) == 150  # breakdown still shows every deduction


def test_empty_is_full_score() -> None:
    assert compute_score([]) == (100, [])
