"""Tests for app.fix.form_fixer (corrected form spec). Sample data only."""

from __future__ import annotations

import pytest
from test_fix_support import fest_form, hand_built_report, make_finding

from app.fix import added_fields as A
from app.fix.form_fixer import build_corrected_form
from app.schemas.check import FieldNecessity, FixAction, Necessity, SuggestedFieldFix
from app.schemas.classify import DataType
from app.schemas.fix import FieldChangeKind
from app.schemas.form import FormField, InputType


def _by_field(cf):
    return {c.field_id: c for c in cf.changes if c.field_id}


def _added(cf):
    return [c for c in cf.changes if c.kind == FieldChangeKind.add]


def test_golden_fixture_changes():
    form, report = fest_form(), hand_built_report()
    cf = build_corrected_form(form, report, None)
    by_id = _by_field(cf)

    # Every original field appears exactly once, in the original order.
    original_ids = [c.field_id for c in cf.changes if c.field_id]
    assert original_ids == [f.field_id for f in sorted(form.fields, key=lambda f: f.position)]
    assert [c.position for c in cf.changes] == list(range(len(cf.changes)))
    assert cf.title == form.title

    # Aadhaar removed (Section 6(1) necessity).
    assert by_id["f6"].kind == FieldChangeKind.remove
    assert by_id["f6"].rule_ids == ["R-NECESSITY"]
    assert by_id["f6"].after_label is None

    # Date of birth replaced by the 18-or-older question from purposes.yaml.
    dob = by_id["f4"]
    assert dob.kind == FieldChangeKind.replace
    assert dob.after_label == "Are you 18 or older?"
    assert dob.after_options == ["Yes", "No"]
    assert dob.after_label_hi and any("\u0900" <= ch <= "\u097f" for ch in dob.after_label_hi)
    assert {"R-NECESSITY", "R-CHILD-CONSENT"} <= set(dob.rule_ids)

    # Phone: no stated purpose -> help text edit with a marked placeholder.
    phone = by_id["f3"]
    assert phone.kind == FieldChangeKind.edit
    assert A.PURPOSE_PLACEHOLDER in (phone.after_help_text or "")
    assert phone.rule_ids == ["R-FIELD-PURPOSE"]
    assert "placeholder" in phone.reason_en.lower()
    assert A.PURPOSE_PLACEHOLDER in cf.summary_en

    # Untouched fields are kept as they were.
    assert by_id["f1"].kind == FieldChangeKind.keep and by_id["f1"].after_label == "Full name"
    assert by_id["f2"].after_help_text == "Your entry pass will be emailed here."


def test_guardian_block_contact_deletion_and_consent_added():
    cf = build_corrected_form(fest_form(), hand_built_report(), None)
    added = _added(cf)
    labels = [c.after_label for c in added]
    # Age question already provided by the DOB replacement, so it is not added twice.
    assert "Are you 18 or older?" not in labels
    for spec in (A.GUARDIAN_NAME, A.GUARDIAN_CONTACT, A.GUARDIAN_CONSENT):
        change = next(c for c in added if c.after_label == spec.label)
        assert "R-CHILD-CONSENT" in change.rule_ids
        assert change.prechecked is False
    guardian_consent = next(c for c in added if c.after_label == A.GUARDIAN_CONSENT.label)
    assert guardian_consent.after_input_type == "checkbox"
    assert guardian_consent.after_label.startswith("I am the parent or lawful guardian")

    contact = next(c for c in added if c.after_label == A.CONTACT_BLOCK.label)
    assert set(contact.rule_ids) == {"R-CONTACT", "R-GRIEVANCE"}
    deletion = next(c for c in added if c.after_label == A.DELETION_BLOCK.label)
    assert deletion.rule_ids == ["R-ERASURE-PLAN"]
    assert A.DELETION_DATE_PLACEHOLDER in deletion.after_help_text

    # Exactly one unticked consent checkbox for the participant, after the notice link.
    consent = [c for c in added if c.after_label == A.CONSENT_CHECKBOX.label]
    assert len(consent) == 1 and consent[0].prechecked is False and consent[0].after_input_type == "checkbox"
    notice = next(c for c in added if c.after_label == A.NOTICE_BLOCK.label)
    assert notice.position < consent[0].position
    assert "R-NOTICE-PRESENT" in notice.rule_ids
    assert all(c.reason_en for c in added)


def test_user_purpose_text_replaces_placeholder():
    cf = build_corrected_form(fest_form(), hand_built_report(), None,
                              field_purposes={"f3": "To send schedule changes by SMS on the event day."})
    phone = _by_field(cf)["f3"]
    assert phone.after_help_text == "Why we ask: To send schedule changes by SMS on the event day."
    assert A.PURPOSE_PLACEHOLDER not in cf.summary_en


def test_deterministic_and_pure():
    form, report = fest_form(), hand_built_report()
    before = (form.model_dump_json(), report.model_dump_json())
    first = build_corrected_form(form, report, None)
    second = build_corrected_form(form, report, None)
    assert first.model_dump() == second.model_dump()
    assert (form.model_dump_json(), report.model_dump_json()) == before


def test_prechecked_consent_is_unticked_and_reused():
    form = fest_form()
    form.fields.append(FormField(field_id="c1", position=9, label="I agree to the privacy notice",
                                 input_type=InputType.checkbox, is_consent_control=True, prechecked=True))
    cf = build_corrected_form(form, hand_built_report(consent_fail=True), None)
    change = _by_field(cf)["c1"]
    assert change.kind == FieldChangeKind.edit and change.prechecked is False
    assert change.rule_ids == ["R-CONSENT-AFFIRMATIVE"]
    # The fixed existing checkbox is reused: no extra participant consent box, notice link comes first.
    assert not any(c.after_label == A.CONSENT_CHECKBOX.label for c in _added(cf))
    notice = next(c for c in cf.changes if c.after_label == A.NOTICE_BLOCK.label)
    assert notice.position < change.position


def test_bundled_consent_is_split_into_separate_unticked_boxes():
    form = fest_form()
    form.fields.append(FormField(field_id="c1", position=9, input_type=InputType.checkbox,
                                 label="I agree to the terms and to receive promotional offers from sponsors",
                                 is_consent_control=True))
    cf = build_corrected_form(form, hand_built_report(consent_fail=True), None)
    main = _by_field(cf)["c1"]
    assert main.kind == FieldChangeKind.replace and main.after_label == A.CONSENT_CHECKBOX.label
    extras = [c for c in cf.changes if c.after_label in (A.OPTIONAL_MARKETING.label, A.OPTIONAL_SHARING.label)]
    assert len(extras) == 2
    assert all(c.prechecked is False and c.after_required is False for c in extras)


def test_multi_option_consent_becomes_one_checkbox_each():
    form = fest_form()
    form.fields.append(FormField(field_id="c1", position=9, input_type=InputType.checkbox, is_consent_control=True,
                                 label="Consent", options=["I agree to registration", "I agree to photos"]))
    cf = build_corrected_form(form, hand_built_report(consent_fail=True), None)
    boxes = [c for c in cf.changes if c.after_label in ("I agree to registration", "I agree to photos")]
    assert [c.kind for c in boxes] == [FieldChangeKind.replace, FieldChangeKind.add]
    assert all(c.after_input_type == "checkbox" and not c.prechecked for c in boxes)


def test_age_question_added_when_form_has_no_age_field():
    form = fest_form()
    form.fields = [f for f in form.fields if f.field_id != "f4"]
    report = hand_built_report()
    report.necessity = [n for n in report.necessity if n.field_id != "f4"]
    report.field_rows = [r for r in report.field_rows if r.field_id != "f4"]
    for row in report.field_rows:
        row.findings = [f for f in row.findings if f.field_id != "f4"]
    cf = build_corrected_form(form, report, None)
    age = [c for c in _added(cf) if c.after_label == "Are you 18 or older?"]
    assert len(age) == 1 and age[0].rule_ids == ["R-CHILD-CONSENT"] and age[0].after_options == ["Yes", "No"]


def test_make_optional():
    report = hand_built_report()
    optional = FieldNecessity(
        field_id="f3", data_type=DataType.phone, matrix_necessity=Necessity.conditional,
        final_necessity=Necessity.excessive, answer=False, reason_en="One contact method is enough.",
        fix=SuggestedFieldFix(action=FixAction.make_optional))
    report.necessity = [optional if n.field_id == "f3" else n for n in report.necessity]
    report.findings = [f for f in report.findings if f.field_id != "f3"]
    report.findings.append(make_finding("R-NECESSITY", "fail", field_id="f3", scope="field", group="field"))
    for row in report.field_rows:
        if row.field_id == "f3":
            row.findings, row.necessity = [], optional
    phone = _by_field(build_corrected_form(fest_form(), report, None))["f3"]
    assert phone.kind == FieldChangeKind.make_optional and phone.after_required is False
    assert phone.rule_ids == ["R-NECESSITY"] and phone.reason_en.startswith("One contact method")


def test_form_without_personal_data_gets_no_additions():
    form = fest_form()
    form.fields = [f for f in form.fields if f.field_id in ("f7", "f8")]
    report = hand_built_report()
    report.field_rows = [r for r in report.field_rows if r.field_id in ("f7", "f8")]
    report.necessity, report.findings, report.form_groups = [], [], []
    cf = build_corrected_form(form, report, None)
    assert [c.kind for c in cf.changes] == [FieldChangeKind.keep, FieldChangeKind.keep]


def test_child_tracking_optin_removed():
    form = fest_form()
    form.fields.append(FormField(field_id="t1", position=9, input_type=InputType.checkbox,
                                 label="Allow us to track your activity for personalised ads"))
    report = hand_built_report()
    report.findings.append(make_finding("R-CHILD-TRACKING", "fail", group="children", refs=("Section 9(3)",)))
    change = _by_field(build_corrected_form(form, report, None))["t1"]
    assert change.kind == FieldChangeKind.remove and change.rule_ids == ["R-CHILD-TRACKING"]


def test_works_with_shared_ruleset():
    loader = pytest.importorskip("app.rules.loader")
    cf = build_corrected_form(fest_form(), hand_built_report(), loader.load_ruleset())
    assert _by_field(cf)["f4"].after_label == "Are you 18 or older?"


def test_specific_consent_question_does_not_replace_main_consent():
    form = fest_form()
    form.fields.append(FormField(field_id="c2", position=9, input_type=InputType.choice, options=["Yes", "No"],
                                 label="Do you consent to photos being taken at the event?"))
    cf = build_corrected_form(form, hand_built_report(), None)
    assert _by_field(cf)["c2"].kind == FieldChangeKind.keep
    assert sum(1 for c in _added(cf) if c.after_label == A.CONSENT_CHECKBOX.label) == 1
