"""Readiness score (against DPDP Lens's rule list) - not a legal verdict.

Start at 100 and subtract per failed rule: must 15, should 8, advisory 3. A field rule that
fails on several fields counts at most FIELD_RULE_CAP times. The score never goes below 0.
Only result == "fail" deducts: "unclear", "check_exemption" and notes never do.
"""

from __future__ import annotations

from typing import Final

from app.schemas.check import Finding, ScoreLine

POINTS: Final[dict[str, int]] = {"must": 15, "should": 8, "advisory": 3}
FIELD_RULE_CAP: Final = 2
MAX_SCORE: Final = 100


def finding_deductions(findings: list[Finding]) -> list[int]:
    """Points each finding costs, in order (field rules: only the first FIELD_RULE_CAP failures count)."""
    used: dict[str, int] = {}
    out: list[int] = []
    for f in findings:
        if f.result != "fail" or f.level not in POINTS:
            out.append(0)
            continue
        n = used.get(f.rule_id, 0)
        cap = FIELD_RULE_CAP if f.scope == "field" else 1
        out.append(POINTS[f.level] if n < cap else 0)
        used[f.rule_id] = n + 1
    return out


def compute_score(findings: list[Finding]) -> tuple[int, list[ScoreLine]]:
    """(score, one ScoreLine per failed rule in order of first failure)."""
    lines: dict[str, ScoreLine] = {}
    for f, points in zip(findings, finding_deductions(findings), strict=True):
        if f.result != "fail" or f.level not in POINTS:
            continue
        line = lines.get(f.rule_id)
        if line is None:
            line = lines[f.rule_id] = ScoreLine(rule_id=f.rule_id, level=f.level, failures=0, counted=0, deduction=0)
        line.failures += 1
        if points:
            line.counted += 1
            line.deduction += points
    total = sum(line.deduction for line in lines.values())
    return max(0, MAX_SCORE - total), list(lines.values())
