"""A read-only index over a CheckReport, used by the form fixer and the notice builder.

Findings can live in `report.findings`, `field_rows[].findings` and `form_groups[].findings`;
this view merges them so the fix step does not depend on where the engine put each one.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.check import CheckReport, FieldNecessity, FieldRow, Finding, Necessity
from app.schemas.classify import DataType


@dataclass
class ReportView:
    findings: list[Finding] = field(default_factory=list)
    rows: dict[str, FieldRow] = field(default_factory=dict)
    necessity: dict[str, FieldNecessity] = field(default_factory=dict)

    def failed_rules(self) -> set[str]:
        return {f.rule_id for f in self.findings if f.result == "fail"}

    def rule_failed(self, rule_id: str) -> bool:
        return any(f.rule_id == rule_id and f.result == "fail" for f in self.findings)

    def rule_result(self, rule_id: str) -> str | None:
        """Most significant result of a form rule: fail > check_exemption > unclear > pass > others."""
        order = ["fail", "check_exemption", "unclear", "pass", "note", "not_applicable"]
        results = [f.result for f in self.findings if f.rule_id == rule_id]
        for r in order:
            if r in results:
                return r
        return None

    def field_result(self, field_id: str, rule_id: str) -> str | None:
        results = [f.result for f in self.findings if f.rule_id == rule_id and f.field_id == field_id]
        for r in ("fail", "check_exemption", "unclear", "pass", "note", "not_applicable"):
            if r in results:
                return r
        return None

    def field_finding(self, field_id: str, rule_id: str) -> Finding | None:
        for f in self.findings:
            if f.rule_id == rule_id and f.field_id == field_id:
                return f
        return None

    def data_type(self, field_id: str) -> DataType | None:
        row = self.rows.get(field_id)
        if row is not None:
            return row.data_type
        nec = self.necessity.get(field_id)
        return nec.data_type if nec is not None else None

    def is_personal(self, field_id: str) -> bool:
        row = self.rows.get(field_id)
        if row is not None:
            return bool(row.is_personal_data)
        nec = self.necessity.get(field_id)
        return nec is not None and nec.final_necessity != Necessity.not_applicable

    def is_high_risk(self, field_id: str) -> bool:
        nec = self.necessity.get(field_id)
        return bool(nec and nec.is_high_risk)


def view_report(report: CheckReport) -> ReportView:
    seen: set[tuple[str, str | None, str, str]] = set()
    merged: list[Finding] = []
    sources: list[Finding] = list(report.findings)
    for row in report.field_rows:
        for f in row.findings:
            # Anchored form rules may carry field_id=None inside a row; keep the row's id for lookups.
            sources.append(f if f.field_id else f.model_copy(update={"field_id": row.field_id}))
    for group in report.form_groups:
        sources.extend(group.findings)
    for f in sources:
        key = (f.rule_id, f.field_id, f.result, f.scope)
        if key not in seen:
            seen.add(key)
            merged.append(f)
    necessity = {n.field_id: n for n in report.necessity}
    for row in report.field_rows:
        if row.necessity is not None:
            necessity.setdefault(row.field_id, row.necessity)
    return ReportView(
        findings=merged,
        rows={row.field_id: row for row in report.field_rows},
        necessity=necessity,
    )
