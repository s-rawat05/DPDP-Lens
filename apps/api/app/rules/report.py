"""Assemble field rows, whole-form groups and counts for a CheckReport."""

from __future__ import annotations

from typing import Final

from app.schemas.check import FieldNecessity, FieldRow, Finding, FixAction, FormGroup, Necessity, ReportCounts
from app.schemas.classify import FieldLabel
from app.schemas.form import NormalisedForm

GROUP_ORDER: Final = ("notice", "contact", "erasure", "consent", "children")
GROUP_TITLES: Final[dict[str, tuple[str, str]]] = {
    "notice": ("Privacy notice", "गोपनीयता सूचना"),
    "contact": ("Contact and grievances", "संपर्क और शिकायत"),
    "erasure": ("Deleting responses", "उत्तर हटाना"),
    "consent": ("Consent", "सहमति"),
    "children": ("Children", "बच्चे"),
}
FLAG_RESULTS: Final = ("fail", "check_exemption")
_RESULT_RANK: Final = {"fail": 0, "check_exemption": 1, "unclear": 2, "pass": 3}
_LEVEL_RANK: Final = {"must": 0, "should": 1, "advisory": 2}


def _display_key(f: Finding, group: str | None) -> tuple[int, int, int, str]:
    own_slot = 0 if (group and f.fix and f.fix.slot == group) else 1  # e.g. R-NOTICE-PRESENT leads "notice"
    return (_RESULT_RANK.get(f.result, 4), _LEVEL_RANK.get(f.level, 3), own_slot, f.rule_id)


def visible(findings: list[Finding], group: str | None = None) -> list[Finding]:
    """Findings to show in a row or group, most important first (not_applicable stays in report.findings)."""
    return sorted((f for f in findings if f.result != "not_applicable"), key=lambda f: _display_key(f, group))


def row_status(nec: FieldNecessity | None, label: FieldLabel, findings: list[Finding]) -> str:
    if nec and nec.final_necessity == Necessity.excessive and nec.fix.action == FixAction.remove:
        return "remove"
    if any(f.result in FLAG_RESULTS for f in findings):
        return "flag"
    if any(f.result == "unclear" for f in findings):
        return "unclear"
    if not label.is_personal_data:
        return "info"
    return "ok"


def build_field_rows(
    form: NormalisedForm, labels: dict[str, FieldLabel], necessity: dict[str, FieldNecessity],
    findings_by_field: dict[str, list[Finding]],
) -> list[FieldRow]:
    rows: list[FieldRow] = []
    for f in sorted(form.fields, key=lambda x: x.position):
        lab = labels[f.field_id]
        nec = necessity.get(f.field_id)
        shown = visible(findings_by_field.get(f.field_id, []))
        rows.append(FieldRow(
            field_id=f.field_id, position=f.position, label=f.label, input_type=f.input_type.value,
            data_type=lab.data_type, is_personal_data=lab.is_personal_data, label_source=lab.label_source.value,
            necessity=nec, status=row_status(nec, lab, shown), findings=shown,  # type: ignore[arg-type]
        ))
    return rows


def build_form_groups(findings_by_group: dict[str, list[Finding]]) -> list[FormGroup]:
    """The five fixed groups (always present, in order), then any other group a rule names."""
    names = list(GROUP_ORDER) + [g for g in findings_by_group if g not in GROUP_ORDER]
    groups: list[FormGroup] = []
    for name in names:
        shown = visible(findings_by_group.get(name, []), name)
        if any(f.result in FLAG_RESULTS for f in shown):
            status = "flag"
        elif any(f.result == "unclear" for f in shown):
            status = "unclear"
        else:
            status = "ok"
        failing = [f for f in shown if f.result in FLAG_RESULTS]
        fix_label = failing[0].fix.label_en if failing and failing[0].fix else ""
        title_en, title_hi = GROUP_TITLES.get(name, (name.replace("_", " ").capitalize(), ""))
        groups.append(FormGroup(group=name, title_en=title_en, title_hi=title_hi, status=status,  # type: ignore[arg-type]
                                fix_label_en=fix_label, findings=shown))
    return groups


def build_counts(rows: list[FieldRow], groups: list[FormGroup], findings: list[Finding],
                 notes: list[Finding]) -> ReportCounts:
    field_issues = sum(1 for r in rows if any(f.result == "fail" for f in r.findings))
    form_issues = sum(1 for g in groups if any(f.result == "fail" for f in g.findings))
    return ReportCounts(
        issues=field_issues + form_issues,
        field_issues=field_issues,
        form_issues=form_issues,
        unclear=sum(1 for f in findings if f.result == "unclear"),
        check_exemption=sum(1 for f in findings if f.result == "check_exemption"),
        notes=len(notes),
        failed_rules=len({f.rule_id for f in findings if f.result == "fail"}),
    )
