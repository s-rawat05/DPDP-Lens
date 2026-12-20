"""Tests for app.classify.keyword_fallback."""

from __future__ import annotations

import json

import pytest

from app.classify.keyword_fallback import (
    classify_field,
    classify_keywords,
    default_taxonomy,
    load_local_taxonomy,
)
from app.core.config import REPO_ROOT
from app.schemas.classify import ALL_SIGNAL_NAMES, DataType, LabelSource
from app.schemas.form import FormField, InputType, NormalisedForm

T = DataType


def golden_form() -> NormalisedForm:
    data = json.loads((REPO_ROOT / "fixtures" / "fest_registration_form.json").read_text(encoding="utf-8"))
    return NormalisedForm.model_validate(data["form"])


def label_of(label: str, input_type: InputType = InputType.short_text, help_text: str = "", **kw: object) -> DataType:
    field = FormField(field_id="x", label=label, input_type=input_type, help_text=help_text, **kw)
    return classify_field(field, default_taxonomy()).data_type


def test_golden_fixture_labels() -> None:
    result = classify_keywords(golden_form())
    assert result.classifier == "keyword"
    assert {f.field_id: f.data_type for f in result.fields} == {
        "f1": T.full_name, "f2": T.email, "f3": T.phone, "f4": T.date_of_birth,
        "f5": T.institution_name, "f6": T.aadhaar_number, "f7": T.non_personal, "f8": T.non_personal,
    }
    by_id = {f.field_id: f for f in result.fields}
    assert by_id["f7"].is_personal_data is False and by_id["f6"].is_personal_data is True
    for f in result.fields:
        assert f.label_source == LabelSource.keyword
        assert 0 < f.confidence <= 0.95
        assert 0 < len(f.reason.split()) <= 20
    assert set(result.signals) == set(ALL_SIGNAL_NAMES)
    assert all(s.source == "keyword" for s in result.signals.values())
    assert result.signals["audience_may_include_children"].value == "true"
    assert result.signals["notice_text_present"].value == "false"


@pytest.mark.parametrize(("label", "expected"), [
    ("पिता का नाम", T.parent_guardian_details),
    ("मोबाइल नंबर", T.phone),
    ("आधार संख्या", T.aadhaar_number),
    ("जन्म तिथि", T.date_of_birth),
    ("ईमेल पता", T.email),
    ("विद्यालय का नाम", T.institution_name),
    ("Name of your college", T.institution_name),
    ("Parent's phone number", T.parent_guardian_details),
    ("Guardian’s mobile number", T.parent_guardian_details),
    ("Father's name", T.parent_guardian_details),
    ("Fathers name", T.parent_guardian_details),
    ("Mother's occupation", T.parent_guardian_details),
    ("Emergency contact", T.emergency_contact),
    ("Emergency contact number", T.emergency_contact),
    ("UPI ID", T.bank_or_upi_details),
    ("Blood group", T.health_information),
    ("Category (SC/ST/OBC)", T.religion_or_caste),
    ("Your name", T.full_name),
    ("Email address", T.email),
    ("WhatsApp number", T.phone),
    ("Roll number", T.roll_or_enrolment_no),
    ("Enrollment No.", T.roll_or_enrolment_no),
    ("Branch", T.course_or_class),
    ("Year of study", T.course_or_class),
    ("Gender", T.gender),
    ("Age", T.age_or_age_band),
    ("Are you 18 or older?", T.age_or_age_band),
    ("Upload your photo", T.photo),
    ("Upload payment screenshot", T.payment_reference),
    ("Transaction ID / UTR", T.payment_reference),
    ("PAN card number", T.pan_number),
    ("Passport number", T.other_government_id),
    ("Current address", T.postal_address),
    ("Pincode", T.postal_address),
    ("Any medical conditions?", T.health_information),
    ("Allergies", T.health_information),
    ("Disability (if any)", T.disability_information),
    ("Religion", T.religion_or_caste),
    ("Signature", T.signature),
    ("Tell us about yourself", T.free_text_personal),
    ("Instagram handle", T.social_media_handle),
    ("LinkedIn profile URL", T.social_media_handle),
    ("How did you hear about us?", T.non_personal),
    ("Team name", T.non_personal),
    ("Rate the event", T.non_personal),
    ("T-shirt size", T.non_personal),
])
def test_realistic_labels(label: str, expected: DataType) -> None:
    assert label_of(label) == expected


def test_input_type_hints() -> None:
    assert label_of("Your answer", InputType.email) == T.email
    assert label_of("College email", InputType.email) == T.email  # generic word loses to the input type
    assert label_of("Parent's email", InputType.email) == T.parent_guardian_details  # specific context wins
    assert label_of("Contact", InputType.phone) == T.phone


def test_word_boundaries() -> None:
    # "age" must not match inside "Package"/"Message", "pan" not inside "Company".
    assert label_of("Package preference", InputType.choice, options=["Basic", "Premium"]) == T.non_personal
    assert label_of("Message", InputType.long_text) == T.free_text_personal
    assert label_of("Company", InputType.dropdown) == T.non_personal


def test_fallbacks_without_keywords() -> None:
    assert label_of("Pick a day", InputType.choice) == T.non_personal
    assert label_of("Anything else?", InputType.long_text) == T.free_text_personal
    low = classify_field(FormField(field_id="x", label="Zxqv"), default_taxonomy())
    assert low.data_type == T.other_personal and low.confidence <= 0.3


def test_help_text_used_when_label_is_vague() -> None:
    field = FormField(field_id="x", label="ID details", help_text="Enter your Aadhaar number")
    out = classify_field(field, default_taxonomy())
    assert out.data_type == T.aadhaar_number and out.confidence < 0.8


def test_consent_checkbox_is_not_personal_data() -> None:
    field = FormField(field_id="c", label="I agree to receive emails", input_type=InputType.checkbox,
                      is_consent_control=True)
    out = classify_field(field, default_taxonomy())
    assert out.data_type == T.non_personal and out.is_personal_data is False


def test_local_taxonomy_matches_enum_and_gives_same_golden_labels() -> None:
    local = load_local_taxonomy()
    assert set(local.types) == set(DataType)
    a = classify_keywords(golden_form(), local)
    b = classify_keywords(golden_form())
    assert [f.data_type for f in a.fields] == [f.data_type for f in b.fields]


def test_rules_loader_taxonomy_is_used_when_available() -> None:
    loader = pytest.importorskip("app.rules.loader")
    assert isinstance(default_taxonomy(), loader.Taxonomy)
