"""Tests for app.rules.necessity (purposes.yaml matrix + groups + user answers)."""

from __future__ import annotations

from app.rules.loader import load_ruleset
from app.rules.necessity import compute_necessity
from app.schemas.check import FieldNecessity, FixAction, Necessity
from app.schemas.classify import FieldLabel
from app.schemas.form import FormField, NormalisedForm, SourceType


def _form(*fields: tuple[str, str, str]) -> tuple[NormalisedForm, list[FieldLabel]]:
    """fields: (field_id, label, data_type) in form order."""
    ff = [FormField(field_id=fid, position=i, label=label) for i, (fid, label, _) in enumerate(fields)]
    labels = [FieldLabel(field_id=fid, data_type=dt, is_personal_data=dt != "non_personal") for fid, _, dt in fields]
    return NormalisedForm(source_type=SourceType.google_form, fields=ff), labels


def _nec(purpose: str, *fields: tuple[str, str, str], answers: dict[str, bool] | None = None,
         ) -> dict[str, FieldNecessity]:
    form, labels = _form(*fields)
    out = compute_necessity(form, labels, purpose, answers or {}, load_ruleset())
    assert [n.field_id for n in out] == [f[0] for f in fields]  # one entry per field, in form order
    return {n.field_id: n for n in out}


def test_needed_and_excessive_from_matrix() -> None:
    n = _nec("event_registration", ("f1", "Full name", "full_name"), ("f2", "Aadhaar number", "aadhaar_number"))
    assert n["f1"].matrix_necessity == n["f1"].final_necessity == Necessity.needed
    assert n["f1"].reason_en and n["f1"].fix.action == FixAction.keep
    assert n["f2"].final_necessity == Necessity.excessive
    assert n["f2"].fix.action == FixAction.remove
    assert n["f2"].is_high_risk is True and n["f2"].reason_hi


def test_dob_is_replaced_with_age_question() -> None:
    n = _nec("event_registration", ("f1", "Date of birth", "date_of_birth"))["f1"]
    assert n.final_necessity == Necessity.excessive
    assert n.fix.action == FixAction.replace
    assert n.fix.replacement_label == "Are you 18 or older?"
    assert n.fix.replacement_label_hi and n.fix.replacement_input_type == "choice"
    assert n.fix.replacement_options == ["Yes", "No"]


def test_dict_replacement() -> None:
    n = _nec("job_or_internship_application", ("f1", "Address", "postal_address"), answers={"f1": False})["f1"]
    assert n.fix.action == FixAction.replace and n.fix.replacement_label == "City you live in"


def test_contact_group_second_member_is_conditional() -> None:
    fields = (("f1", "Email", "email"), ("f2", "Phone", "phone"))
    n = _nec("event_registration", *fields)
    assert n["f1"].final_necessity == Necessity.needed
    assert n["f2"].matrix_necessity == n["f2"].final_necessity == Necessity.conditional
    assert n["f2"].question_en and "email" in n["f2"].question_en.lower() and n["f2"].answer is None
    yes = _nec("event_registration", *fields, answers={"f2": True})["f2"]
    assert yes.matrix_necessity == Necessity.conditional and yes.final_necessity == Necessity.needed
    assert yes.answer is True and yes.fix.action == FixAction.keep
    no = _nec("event_registration", *fields, answers={"f2": False})["f2"]
    assert no.final_necessity == Necessity.excessive and no.fix.action == FixAction.make_optional
    assert no.answer is False and no.reason_en == no.fix.note_en


def test_group_order_follows_the_form() -> None:
    # Phone first: it satisfies the group, so email (later) uses its when_group_satisfied spec.
    n = _nec("patient_intake", ("f1", "Phone", "phone"), ("f2", "Email", "email"))
    assert n["f1"].final_necessity == Necessity.needed
    assert n["f2"].matrix_necessity == Necessity.conditional
    assert "phone" in (n["f2"].question_en or "").lower()
    alone = _nec("event_registration", ("f1", "Phone", "phone"))["f1"]
    assert alone.final_necessity == Necessity.needed  # first member present -> needed


def test_defaults_for_types_not_in_matrix() -> None:
    n = _nec("event_registration", ("f1", "Your signature", "signature"), ("f2", "PAN", "pan_number"))
    sig = n["f1"]
    assert sig.matrix_necessity == Necessity.conditional
    assert sig.question_en == "Do you really need “Your signature” for event registration?"
    assert sig.question_hi and "Your signature" in sig.question_hi and "कार्यक्रम पंजीकरण" in sig.question_hi
    assert n["f2"].final_necessity == Necessity.excessive and n["f2"].fix.action == FixAction.remove
    no = _nec("event_registration", ("f1", "Your signature", "signature"), answers={"f1": False})["f1"]
    assert no.final_necessity == Necessity.excessive and no.fix.action == FixAction.remove


def test_other_purpose_makes_everything_conditional_or_high_risk_excessive() -> None:
    n = _nec("other", ("f1", "Name", "full_name"), ("f2", "Blood group", "health_information"))
    assert n["f1"].final_necessity == Necessity.conditional
    assert n["f2"].final_necessity == Necessity.excessive


def test_conditional_unanswered_and_non_personal() -> None:
    n = _nec("event_registration", ("f1", "Photo", "photo"), ("f2", "T-shirt size", "non_personal"))
    assert n["f1"].final_necessity == Necessity.conditional and n["f1"].question_en
    assert n["f1"].fix.action == FixAction.keep
    assert n["f2"].matrix_necessity == n["f2"].final_necessity == Necessity.not_applicable
    assert n["f2"].question_en is None


def test_answers_for_non_conditional_items_are_ignored() -> None:
    n = _nec("event_registration", ("f1", "Aadhaar", "aadhaar_number"), answers={"f1": True})["f1"]
    assert n.final_necessity == Necessity.excessive and n.answer is None


def test_missing_label_is_treated_as_not_personal() -> None:
    form, _ = _form(("f1", "Name", "full_name"))
    out = compute_necessity(form, [], "event_registration", {}, load_ruleset())
    assert out[0].final_necessity == Necessity.not_applicable


def test_high_risk_conditional_answered_yes() -> None:
    n = _nec("admission_application", ("f1", "Aadhaar", "aadhaar_number"), answers={"f1": True})["f1"]
    assert n.is_high_risk and n.matrix_necessity == Necessity.conditional
    assert n.final_necessity == Necessity.needed
