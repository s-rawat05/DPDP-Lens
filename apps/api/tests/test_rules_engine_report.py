"""Rule engine: exemptions, notes, unclear handling, row/group assembly, counts, open questions."""

from __future__ import annotations

import dataclasses
from datetime import date
from typing import Any

from app.rules.engine import run_check
from app.rules.loader import load_ruleset
from app.schemas.check import CheckContext, CheckReport, Finding
from app.schemas.classify import ALL_SIGNAL_NAMES, FieldLabel, Signal
from app.schemas.form import FormField, NormalisedForm, SourceType

DESC = "Privacy notice: we collect your full name and email address to register you."


def fld(fid: str, label: str, dt: str = "non_personal", **kw: Any) -> tuple[FormField, FieldLabel]:
    return (FormField(field_id=fid, label=label, **kw),
            FieldLabel(field_id=fid, data_type=dt, is_personal_data=dt != "non_personal"))


NAME = fld("f1", "Full name", "full_name")
EMAIL = fld("f2", "Email address", "email", input_type="email")


def ctx(*fields: tuple[FormField, FieldLabel], signals: dict[str, str] | None = None, purpose: str = "event_registration",
        org_type: str = "other", answers: dict[str, bool] | None = None, context: dict[str, bool] | None = None,
        source: str = "google_form", as_of: date | None = None) -> CheckContext:
    fields = fields or (NAME, EMAIL)
    good = {n: "true" for n in ALL_SIGNAL_NAMES} | {"audience_may_include_children": "false",
                                                    "marketing_or_tracking_optin": "false"}
    good.update(signals or {})
    return CheckContext(
        form=NormalisedForm(source_type=SourceType(source), description_text=DESC,
                            fields=[f.model_copy(update={"position": i}) for i, (f, _) in enumerate(fields)]),
        labels=[lab for _, lab in fields],
        signals={n: Signal(name=n, value=v, note="LLM and keyword detector disagree" if v == "unclear" else "")
                 for n, v in good.items()},  # type: ignore[arg-type]
        purpose=purpose, org_type=org_type, necessity_answers=answers or {},  # type: ignore[arg-type]
        context_answers=context or {}, as_of=as_of,
    )


def get(report: CheckReport, rule_id: str, field_id: str | None = None) -> Finding:
    return next(f for f in report.findings if f.rule_id == rule_id and (field_id is None or f.field_id == field_id))


def row(report: CheckReport, field_id: str) -> Any:
    return next(r for r in report.field_rows if r.field_id == field_id)


def group(report: CheckReport, name: str) -> Any:
    return next(g for g in report.form_groups if g.group == name)


ADS = fld("f9", "Send me personalised ads", input_type="checkbox")
HEALTH = fld("f3", "Any allergies or medical conditions?", "health_information")


# ---------------------------------------------------------------- exemptions


def test_clinic_patient_intake_downgrades_child_rules() -> None:
    c = ctx(NAME, fld("f2", "Phone", "phone"), HEALTH, ADS, purpose="patient_intake",
            org_type="clinical_establishment", context={"audience_may_include_children": True})
    report = run_check(c)
    for rid in ("R-CHILD-CONSENT", "R-CHILD-TRACKING"):
        f = get(report, rid)
        assert f.result == "check_exemption" and f.exemption_id == "EX-4S-A1"
        assert f.exemption_note and "may not apply" in f.exemption_note
        assert f.deduction == 0 and f.details["exemption_refs"]
    assert not {"R-CHILD-CONSENT", "R-CHILD-TRACKING"} & {line.rule_id for line in report.breakdown}
    assert report.counts.check_exemption == 2
    assert group(report, "children").status == "flag"


def test_same_form_without_exemption_fails() -> None:
    c = ctx(NAME, fld("f2", "Phone", "phone"), HEALTH, ADS, purpose="patient_intake",
            org_type="ngo", context={"audience_may_include_children": True})
    report = run_check(c)
    assert get(report, "R-CHILD-CONSENT").result == "fail"
    assert get(report, "R-CHILD-TRACKING").result == "fail"


def test_education_exemption_covers_tracking_only() -> None:
    c = ctx(NAME, EMAIL, ADS, org_type="educational_institution", context={"audience_may_include_children": True})
    report = run_check(c)
    assert get(report, "R-CHILD-TRACKING").result == "check_exemption"
    assert get(report, "R-CHILD-TRACKING").exemption_id == "EX-4S-A3"
    assert get(report, "R-CHILD-CONSENT").result == "fail"


def test_exemption_never_touches_a_passing_rule() -> None:
    c = ctx(NAME, EMAIL, org_type="clinical_establishment", purpose="patient_intake",
            context={"audience_may_include_children": True})
    assert get(run_check(c), "R-CHILD-TRACKING").result == "pass"


# ---------------------------------------------------------------- notes


def test_notes() -> None:
    report = run_check(ctx(org_type="startup", context={"audience_may_include_children": True}))
    ids = [n.rule_id for n in report.notes]
    assert ids == ["NOTE-SEC7A", "NOTE-SEC17-3", "NOTE-4S-B6"]
    for n in report.notes:
        assert n.scope == "note" and n.result == "note" and n.level == "info" and n.deduction == 0
        assert n.refs and n.message_en and n.verified is False
    assert not any(f.scope == "note" for f in report.findings)
    assert report.counts.notes == 3
    assert [n.rule_id for n in run_check(ctx(fld("f1", "T-shirt size"))).notes] == []


def test_paper_note_depends_on_digitisation_answer() -> None:
    unanswered = run_check(ctx(source="paper"))
    paper = next(n for n in unanswered.notes if n.rule_id == "NOTE-SEC3-PAPER")
    assert paper.details["applies"] == "unclear"
    q = next(q for q in unanswered.open_questions if q["key"] == "responses_digitised")
    assert q["kind"] == "context" and "NOTE-SEC3-PAPER" in q["rule_ids"]
    no = run_check(ctx(source="paper", context={"responses_digitised": False}))
    assert next(n for n in no.notes if n.rule_id == "NOTE-SEC3-PAPER").details["applies"] == "yes"
    yes = run_check(ctx(source="paper", context={"responses_digitised": True}))
    assert "NOTE-SEC3-PAPER" not in [n.rule_id for n in yes.notes]


# ---------------------------------------------------------------- unclear handling


def test_unclear_signal_gives_unclear_without_deduction() -> None:
    report = run_check(ctx(signals={"contact_person": "unclear"}))
    f = get(report, "R-CONTACT")
    assert f.result == "unclear" and f.deduction == 0 and f.details["unknowns"] == ["signals.contact_person"]
    assert report.score == 100 and report.counts.unclear == 1 and report.counts.issues == 0
    assert group(report, "contact").status == "unclear"
    q = next(q for q in report.open_questions if q["key"] == "contact_person")
    assert q["kind"] == "signal" and q["rule_ids"] == ["R-CONTACT"] and q["question_en"] and q["note"]


def test_unanswered_conditional_is_unclear_and_asked() -> None:
    report = run_check(ctx(NAME, EMAIL, fld("f3", "Phone", "phone")))
    assert get(report, "R-NECESSITY", "f3").result == "unclear"
    assert get(report, "R-FIELD-PURPOSE", "f3").result == "unclear"
    assert row(report, "f3").status == "unclear"
    assert report.score == 100 - 15  # notice no longer lists every field (phone): R-NOTICE-ITEMISED fails
    q = next(q for q in report.open_questions if q["kind"] == "necessity")
    assert q["field_id"] == "f3" and q["question_en"].startswith("You already ask for an email")
    assert set(q["rule_ids"]) == {"R-NECESSITY", "R-FIELD-PURPOSE"}


def test_unclear_audience_and_upload_context() -> None:
    upload = fld("f3", "Upload photo", "photo", input_type="file_upload")
    report = run_check(ctx(NAME, EMAIL, upload, purpose="admission_application",
                           signals={"audience_may_include_children": "unclear"}))
    assert get(report, "R-CHILD-CONSENT").result == "unclear"
    assert get(report, "R-UPLOAD-SECURITY", "f3").result == "unclear"
    keys = [(q["kind"], q["key"]) for q in report.open_questions]
    assert keys.count(("context", "audience_may_include_children")) == 1  # asked once, as a context question
    assert ("signal", "audience_may_include_children") not in keys
    assert ("context", "upload_safeguards_confirmed") in keys
    audience = next(q for q in report.open_questions if q["key"] == "audience_may_include_children")
    assert {"R-CHILD-CONSENT", "NOTE-4S-B6"} <= set(audience["rule_ids"]) and audience["note"]
    assert get(report, "R-CHILD-TRACKING").result == "pass"  # passes whether or not it applies
    answered = run_check(ctx(NAME, EMAIL, signals={"audience_may_include_children": "unclear"},
                             context={"audience_may_include_children": False}))
    assert get(answered, "R-CHILD-CONSENT").result == "not_applicable"
    assert answered.open_questions == []


def test_rule_that_cannot_be_evaluated_is_unclear_not_pass() -> None:
    rs = load_ruleset()
    broken = rs.rule("R-CONTACT").model_copy(update={"check": "form.source_type"})  # not a true/false value
    rules = [broken if r.id == "R-CONTACT" else r for r in rs.rules]
    report = run_check(ctx(), dataclasses.replace(rs, rules=rules))
    assert get(report, "R-CONTACT").result == "unclear"


# ---------------------------------------------------------------- rows, anchoring, counts


def test_row_statuses_and_anchoring() -> None:
    fields = (NAME, EMAIL, fld("f3", "Date of birth", "date_of_birth"), fld("f4", "Aadhaar", "aadhaar_number"),
              fld("f5", "Photo", "photo"), fld("f6", "Gender", "gender"), fld("f7", "T-shirt size"))
    report = run_check(ctx(*fields, answers={"f6": False}, context={"audience_may_include_children": True}))
    assert row(report, "f1").status == "ok"
    assert row(report, "f3").status == "flag"  # replace -> flag, plus anchored R-CHILD-CONSENT
    assert {f.rule_id for f in row(report, "f3").findings} >= {"R-NECESSITY", "R-CHILD-CONSENT"}
    assert get(report, "R-CHILD-CONSENT").field_id == "f3"
    assert row(report, "f4").status == "remove"
    assert row(report, "f5").status == "unclear"
    assert row(report, "f6").status == "flag"  # answered no -> make optional
    assert row(report, "f7").status == "info" and row(report, "f7").necessity.final_necessity == "not_applicable"
    assert all(f.result != "not_applicable" for r in report.field_rows for f in r.findings)
    assert "R-CHILD-CONSENT" not in {f.rule_id for f in group(report, "children").findings}
    no_anchor = run_check(ctx(context={"audience_may_include_children": True}))
    assert get(no_anchor, "R-CHILD-CONSENT").field_id is None
    assert "R-CHILD-CONSENT" in {f.rule_id for f in group(no_anchor, "children").findings}


def test_counts_and_group_fix_label() -> None:
    fields = (NAME, EMAIL, fld("f3", "Aadhaar", "aadhaar_number"), fld("f4", "PAN", "pan_number"))
    report = run_check(ctx(*fields, signals={"notice_text_present": "false", "withdrawal_means": "false"}))
    c = report.counts
    assert (c.field_issues, c.form_issues, c.issues) == (2, 1, 3)
    assert c.failed_rules == len({f.rule_id for f in report.findings if f.result == "fail"})
    notice = group(report, "notice")
    assert notice.status == "flag" and notice.findings[0].rule_id == "R-NOTICE-PRESENT"
    assert notice.fix_label_en == "Add the generated notice"
    assert sum(f.deduction for f in report.findings) == 100 - report.score


def test_in_force_detail_uses_as_of() -> None:
    before = run_check(ctx(as_of=date(2026, 12, 20)))
    assert get(before, "R-CONTACT").details["in_force"] is False
    after = run_check(ctx(as_of=date(2027, 6, 1)))
    assert get(after, "R-CONTACT").details["in_force"] is True
