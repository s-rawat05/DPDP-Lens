"""Shared helpers for the fix tests (no tests here).

Builds a hand-made CheckReport for fixtures/fest_registration_form.json that mirrors what the rules
engine reports for the golden fixture, so the fix tests run even before the engine exists.
Sample data only.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from app.schemas.check import (
    CheckReport,
    FieldNecessity,
    FieldRow,
    Finding,
    FixAction,
    FormGroup,
    Necessity,
    ReportCounts,
    RuleRef,
    SuggestedFieldFix,
)
from app.schemas.classify import DataType
from app.schemas.form import NormalisedForm
from app.schemas.org import OrgProfile

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE = REPO_ROOT / "fixtures" / "fest_registration_form.json"

NOTICE_URL = "https://lens.example.org/p/gehu-fest/n/n-123"
WITHDRAW_URL = "https://lens.example.org/p/gehu-fest/n/n-123?action=withdraw"
REQUEST_URL = "https://lens.example.org/p/gehu-fest/n/n-123?action=request"
DELETION = date(2027, 3, 31)

TYPES = {
    "f1": DataType.full_name, "f2": DataType.email, "f3": DataType.phone, "f4": DataType.date_of_birth,
    "f5": DataType.institution_name, "f6": DataType.aadhaar_number, "f7": DataType.non_personal,
    "f8": DataType.non_personal,
}


def load_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def fest_form() -> NormalisedForm:
    return NormalisedForm.model_validate(load_fixture()["form"]).with_hash()


def sample_org(**update: Any) -> OrgProfile:
    base: dict[str, Any] = dict(
        name="GEHU Fest Committee (sample)", slug="gehu-fest", org_type="educational_institution",
        contact_name="Asha Rawat", contact_email="privacy@fest.example.org", contact_phone="+91 90000 00000",
        dpo_name="", default_retention_days=90, request_response_days=30,
    )
    base.update(update)
    return OrgProfile(**base)


def make_finding(rule_id: str, result: str, *, field_id: str | None = None, group: str = "other",
             scope: str = "form", level: str = "must", refs: tuple[str, ...] = ("Section 5(1)",)) -> Finding:
    return Finding(
        rule_id=rule_id, title=rule_id, scope=scope, field_id=field_id, result=result, level=level,
        refs=[RuleRef(instrument="DPDP Act 2023", provision=p) for p in refs], message_en=f"{rule_id} {result}",
        deduction={"must": 15, "should": 8, "advisory": 3}[level] if result == "fail" else 0, group=group,
    )


def _necessity() -> list[FieldNecessity]:
    age = SuggestedFieldFix(action=FixAction.replace, replacement_label="Are you 18 or older?",
                            replacement_label_hi="क्या आपकी आयु 18 वर्ष या उससे अधिक है?",
                            replacement_input_type="choice", replacement_options=["Yes", "No"])
    return [
        FieldNecessity(field_id="f1", data_type=DataType.full_name, matrix_necessity=Necessity.needed,
                       final_necessity=Necessity.needed, reason_en="Needed to identify the person.",
                       reason_hi="व्यक्ति की पहचान के लिए आवश्यक।"),
        FieldNecessity(field_id="f2", data_type=DataType.email, matrix_necessity=Necessity.needed,
                       final_necessity=Necessity.needed,
                       reason_en="One contact method is needed to reach the person about this.",
                       reason_hi="इस बारे में संपर्क करने के लिए एक संपर्क माध्यम आवश्यक है।"),
        FieldNecessity(field_id="f3", data_type=DataType.phone, matrix_necessity=Necessity.conditional,
                       final_necessity=Necessity.needed, answer=True,
                       question_en="You already ask for an email. Will you also call or text people?"),
        FieldNecessity(field_id="f4", data_type=DataType.date_of_birth, matrix_necessity=Necessity.excessive,
                       final_necessity=Necessity.excessive, fix=age,
                       reason_en="A full date of birth is more than you need. Ask only whether the person is 18 or older."),
        FieldNecessity(field_id="f5", data_type=DataType.institution_name, matrix_necessity=Necessity.needed,
                       final_necessity=Necessity.needed,
                       reason_en="Needed to confirm eligibility and print certificates.",
                       reason_hi="पात्रता की पुष्टि और प्रमाणपत्र छापने के लिए आवश्यक।"),
        FieldNecessity(field_id="f6", data_type=DataType.aadhaar_number, matrix_necessity=Necessity.excessive,
                       final_necessity=Necessity.excessive, is_high_risk=True,
                       fix=SuggestedFieldFix(action=FixAction.remove),
                       reason_en="Aadhaar is not needed for this purpose. Remove the field."),
    ]


def hand_built_report(*, contact_ok: bool = False, consent_fail: bool = False) -> CheckReport:
    """CheckReport for the golden fixture, mirroring the expected golden rows (sample)."""
    form = fest_form()
    necessity = {n.field_id: n for n in _necessity()}
    field_findings = {
        "f3": [make_finding("R-FIELD-PURPOSE", "fail", field_id="f3", scope="field", group="field",
                        refs=("Section 5(1)", "Rule 3"))],
        "f4": [make_finding("R-NECESSITY", "fail", field_id="f4", scope="field", group="field", refs=("Section 6(1)",)),
               make_finding("R-CHILD-CONSENT", "fail", field_id="f4", group="children",
                        refs=("Section 9(1)", "Rule 10"))],
        "f6": [make_finding("R-NECESSITY", "fail", field_id="f6", scope="field", group="field", refs=("Section 6(1)",))],
    }
    rows = [
        FieldRow(field_id=f.field_id, position=f.position, label=f.label, input_type=f.input_type.value,
                 data_type=TYPES[f.field_id], is_personal_data=TYPES[f.field_id] != DataType.non_personal,
                 label_source="keyword", necessity=necessity.get(f.field_id),
                 status="remove" if f.field_id in ("f4", "f6") else ("flag" if f.field_id == "f3" else "ok"),
                 findings=field_findings.get(f.field_id, []))
        for f in form.fields
    ]
    groups = {
        "notice": [make_finding(r, "fail", group="notice") for r in
                   ("R-NOTICE-PRESENT", "R-NOTICE-ITEMISED", "R-WITHDRAWAL", "R-RIGHTS-COMPLAINT")]
        + [make_finding("R-NOTICE-PURPOSE", "pass", group="notice"),
           make_finding("R-LANGUAGE-OPTION", "fail", group="notice", level="should")],
        "contact": [make_finding("R-CONTACT", "pass" if contact_ok else "fail", group="contact"),
                    make_finding("R-GRIEVANCE", "fail", group="contact", level="should")],
        "erasure": [make_finding("R-ERASURE-PLAN", "fail", group="erasure", level="advisory")],
        "consent": [make_finding("R-CONSENT-AFFIRMATIVE", "fail" if consent_fail else "pass", group="consent")],
        "children": [make_finding("R-CHILD-TRACKING", "pass", group="children")],
    }
    form_groups = [FormGroup(group=g, title_en=g.title(), status="flag", findings=fs) for g, fs in groups.items()]
    findings = [f for fs in field_findings.values() for f in fs] + [f for fs in groups.values() for f in fs]
    deduction = sum(f.deduction for f in findings)
    return CheckReport(
        score=max(0, 100 - deduction), breakdown=[], findings=findings, field_rows=rows, form_groups=form_groups,
        notes=[], counts=ReportCounts(issues=sum(1 for f in findings if f.result == "fail")),
        necessity=list(necessity.values()), rules_version="test+sample", duties_effective_from=date(2027, 5, 13),
    )
