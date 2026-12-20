"""Rule engine: a passing AND a failing fixture for every rule in rules/rules/."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from app.core.config import get_settings
from app.rules.engine import DISCLAIMER, SCORE_LABEL, run_check
from app.rules.loader import load_ruleset
from app.schemas.check import CheckContext, CheckReport, Finding
from app.schemas.classify import ALL_SIGNAL_NAMES, FieldLabel, Signal
from app.schemas.form import FormField, NormalisedForm, SourceType

GOOD_DESC = "Privacy notice: we collect your full name and email address to register you for the event."


def fld(fid: str, label: str, dt: str = "non_personal", **kw: Any) -> tuple[FormField, FieldLabel]:
    return (FormField(field_id=fid, label=label, **kw),
            FieldLabel(field_id=fid, data_type=dt, is_personal_data=dt != "non_personal"))


NAME = fld("f1", "Full name", "full_name", required=True)
EMAIL = fld("f2", "Email address", "email", input_type="email", required=True)


def ctx(*fields: tuple[FormField, FieldLabel], bad: tuple[str, ...] = (), unclear: tuple[str, ...] = (),
        children: bool | None = False, purpose: str = "event_registration", org_type: str = "other",
        answers: dict[str, bool] | None = None, context: dict[str, bool] | None = None,
        description: str = GOOD_DESC, source: str = "google_form",
        field_purposes: dict[str, str] | None = None) -> CheckContext:
    """A compliant baseline (all good signals, notice itemising name + email) with targeted changes."""
    fields = fields or (NAME, EMAIL)
    ff = []
    for i, (f, _) in enumerate(fields):
        ff.append(f.model_copy(update={"position": i}))
    sig = {}
    for n in ALL_SIGNAL_NAMES:
        good = "false" if n in ("audience_may_include_children", "marketing_or_tracking_optin") else "true"
        value = "unclear" if n in unclear else (("true" if good == "false" else "false") if n in bad else good)
        sig[n] = Signal(name=n, value=value)  # type: ignore[arg-type]
    ctx_answers = dict(context or {})
    if children is not None:
        ctx_answers.setdefault("audience_may_include_children", children)
    return CheckContext(
        form=NormalisedForm(source_type=SourceType(source), title="Sample form", description_text=description,
                            fields=ff),
        labels=[lab for _, lab in fields], signals=sig, purpose=purpose, org_type=org_type,  # type: ignore[arg-type]
        necessity_answers=answers or {}, context_answers=ctx_answers, field_purposes=field_purposes or {},
    )


def finding(report: CheckReport, rule_id: str, field_id: str | None = None) -> Finding:
    hits = [f for f in report.findings if f.rule_id == rule_id and (field_id is None or f.field_id == field_id)]
    assert len(hits) == 1, (rule_id, field_id, [(h.field_id, h.result) for h in hits])
    return hits[0]


PHONE_PURPOSE = fld("f3", "Phone number", "phone", input_type="phone",
                    help_text="We will use this to text you about schedule changes.")
PHONE_BARE = fld("f3", "Phone number", "phone", input_type="phone")
AGE_Q = fld("f4", "Are you 18 or older?", "age_or_age_band", input_type="choice", options=["Yes", "No"])
GUARDIAN = fld("f5", "I am the parent or guardian of the participant and I give consent", input_type="checkbox",
               is_consent_control=True)
ADS = fld("f6", "Send me personalised ads and offers", input_type="checkbox")
AADHAAR_OK = fld("f3", "Aadhaar number", "aadhaar_number",
                 help_text="Required for the government scholarship scheme, as the scheme rules ask.")
AADHAAR_BARE = fld("f3", "Aadhaar number", "aadhaar_number")
PHOTO_UPLOAD = fld("f3", "Upload a passport-size photo", "photo", input_type="file_upload")
CONSENT_OK = fld("f3", "I agree to receive event updates by email", input_type="checkbox", is_consent_control=True)
CONSENT_TICKED = fld("f3", "I agree to receive event updates by email", input_type="checkbox",
                     is_consent_control=True, prechecked=True)

Case = tuple[Callable[[], CheckContext], str | None]
SIGNAL_RULES = {
    "R-NOTICE-PRESENT": "notice_text_present", "R-NOTICE-PURPOSE": "purpose_stated",
    "R-WITHDRAWAL": "withdrawal_means", "R-RIGHTS-COMPLAINT": "rights_and_complaint_info",
    "R-CONTACT": "contact_person", "R-GRIEVANCE": "grievance_info",
    "R-ERASURE-PLAN": "retention_or_deletion_date", "R-LANGUAGE-OPTION": "language_option",
}

PASSING: dict[str, Case] = {
    **{rid: ((lambda: ctx()), None) for rid in SIGNAL_RULES},
    "R-NOTICE-ITEMISED": (lambda: ctx(), None),
    "R-CONSENT-AFFIRMATIVE": (lambda: ctx(NAME, EMAIL, CONSENT_OK), None),
    "R-CHILD-CONSENT": (lambda: ctx(NAME, EMAIL, AGE_Q, GUARDIAN, children=True), None),
    "R-CHILD-TRACKING": (lambda: ctx(NAME, EMAIL, children=True), None),
    "R-NECESSITY": (lambda: ctx(), "f1"),
    "R-FIELD-PURPOSE": (lambda: ctx(NAME, EMAIL, PHONE_PURPOSE, answers={"f3": True}), "f3"),
    "R-HIGH-RISK-FIELD": (lambda: ctx(NAME, EMAIL, AADHAAR_OK, purpose="admission_application",
                                      answers={"f3": True}), "f3"),
    "R-UPLOAD-SECURITY": (lambda: ctx(NAME, EMAIL, PHOTO_UPLOAD, purpose="admission_application",
                                      context={"upload_safeguards_confirmed": True}), "f3"),
}
FAILING: dict[str, Case] = {
    **{rid: ((lambda s=sig: ctx(bad=(s,))), None) for rid, sig in SIGNAL_RULES.items()},
    "R-NOTICE-ITEMISED": (lambda: ctx(NAME, EMAIL, PHONE_PURPOSE, answers={"f3": True}), None),
    "R-CONSENT-AFFIRMATIVE": (lambda: ctx(NAME, EMAIL, CONSENT_TICKED), None),
    "R-CHILD-CONSENT": (lambda: ctx(NAME, EMAIL, children=True), None),
    "R-CHILD-TRACKING": (lambda: ctx(NAME, EMAIL, ADS, children=True), None),
    "R-NECESSITY": (lambda: ctx(NAME, EMAIL, AADHAAR_BARE), "f3"),
    "R-FIELD-PURPOSE": (lambda: ctx(NAME, EMAIL, PHONE_BARE, answers={"f3": True}), "f3"),
    "R-HIGH-RISK-FIELD": (lambda: ctx(NAME, EMAIL, AADHAAR_BARE, purpose="admission_application",
                                      answers={"f3": True}), "f3"),
    "R-UPLOAD-SECURITY": (lambda: ctx(NAME, EMAIL, PHOTO_UPLOAD, purpose="admission_application",
                                      context={"upload_safeguards_confirmed": False}), "f3"),
}


def test_every_rule_has_a_passing_and_a_failing_fixture() -> None:
    ids = {r.id for r in load_ruleset().rules}
    assert set(PASSING) == ids
    assert set(FAILING) == ids


@pytest.mark.parametrize("rule_id", sorted(PASSING))
def test_rule_passes(rule_id: str) -> None:
    build, field_id = PASSING[rule_id]
    report = run_check(build())
    f = finding(report, rule_id, field_id)
    assert f.result == "pass", (f.result, f.details)
    assert f.deduction == 0
    assert rule_id not in {line.rule_id for line in report.breakdown}


@pytest.mark.parametrize("rule_id", sorted(FAILING))
def test_rule_fails(rule_id: str) -> None:
    build, field_id = FAILING[rule_id]
    report = run_check(build())
    rule = load_ruleset().rule(rule_id)
    f = finding(report, rule_id, field_id)
    assert f.result == "fail", (f.result, f.details)
    assert f.level == rule.level and f.refs == rule.refs and f.fix == rule.fix
    assert f.deduction == {"must": 15, "should": 8, "advisory": 3}[rule.level]
    assert f.verified is (rule.verified_by is not None)
    assert f.effective_from == rule.effective_from
    assert "{label}" not in f.message_en and "{necessity_reason" not in f.message_en + f.message_hi
    line = next(line for line in report.breakdown if line.rule_id == rule_id)
    assert line.deduction == f.deduction


def test_baseline_form_is_fully_compliant() -> None:
    report = run_check(ctx())
    assert report.score == 100 and report.breakdown == []
    assert all(f.result in ("pass", "not_applicable") for f in report.findings)
    assert report.counts.issues == 0 and report.open_questions == []


def test_report_metadata() -> None:
    report = run_check(ctx())
    assert report.disclaimer == DISCLAIMER == "DPDP Lens is a compliance aid, not legal advice."
    assert report.score_label == SCORE_LABEL == "Readiness score (against DPDP Lens's rule list)"
    assert report.rules_version == load_ruleset().version
    assert report.duties_effective_from == get_settings().dpdp_duties_effective_date
    assert [g.group for g in report.form_groups] == ["notice", "contact", "erasure", "consent", "children"]
    assert all(g.status == "ok" for g in report.form_groups)


def test_message_placeholders_are_filled() -> None:
    report = run_check(ctx(NAME, EMAIL, AADHAAR_BARE))
    nec = finding(report, "R-NECESSITY", "f3")
    assert nec.message_en == "Aadhaar number: Aadhaar is not needed for this purpose. Remove the field."
    assert nec.message_hi.startswith("Aadhaar number: ") and "आधार" in nec.message_hi
    assert nec.details["necessity_fix"]["action"] == "remove"
    purpose = finding(run_check(FAILING["R-FIELD-PURPOSE"][0]()), "R-FIELD-PURPOSE", "f3")
    assert purpose.message_en == "Phone number is collected with no stated purpose."


def test_purpose_stated_user_confirmation_overrides_detection() -> None:
    c = ctx(NAME, EMAIL, PHONE_BARE, answers={"f3": True}, context={"purpose_stated:f3": True})
    f = finding(run_check(c), "R-FIELD-PURPOSE", "f3")
    assert f.result == "pass" and f.details["purpose_stated_source"] == "user"
    c = ctx(NAME, EMAIL, PHONE_PURPOSE, answers={"f3": True}, context={"purpose_stated:f3": False})
    assert finding(run_check(c), "R-FIELD-PURPOSE", "f3").result == "fail"


def test_typed_field_purpose_does_not_make_the_form_pass() -> None:
    c = ctx(NAME, EMAIL, PHONE_BARE, answers={"f3": True}, field_purposes={"f3": "To text schedule changes"})
    f = finding(run_check(c), "R-FIELD-PURPOSE", "f3")
    assert f.result == "fail" and f.details["user_purpose_text"] == "To text schedule changes"


def test_high_risk_rule_skips_fields_marked_for_removal() -> None:
    report = run_check(ctx(NAME, EMAIL, AADHAAR_BARE))  # event_registration: Aadhaar is excessive
    assert finding(report, "R-HIGH-RISK-FIELD", "f3").result == "not_applicable"


def test_form_rules_not_applicable_without_personal_data() -> None:
    report = run_check(ctx(fld("f1", "T-shirt size"), description=""))
    form_rules = [f for f in report.findings if f.scope == "form" and f.rule_id != "R-CHILD-TRACKING"]
    assert {f.result for f in form_rules} <= {"not_applicable"}
    assert report.score == 100
    assert report.field_rows[0].status == "info" and report.field_rows[0].findings == []
