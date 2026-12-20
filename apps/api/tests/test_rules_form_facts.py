"""Tests for app.rules.form_facts (deterministic EN + HI form facts)."""

from __future__ import annotations

from typing import Any

from app.rules.expr import UNKNOWN
from app.rules.form_facts import compute_form_facts, field_purpose_stated
from app.schemas.classify import FieldLabel, Signal
from app.schemas.form import FormField, FormSection, NormalisedForm, SourceType


def F(fid: str, label: str, dt: str = "non_personal", **kw: Any) -> tuple[FormField, FieldLabel]:  # noqa: N802
    return (FormField(field_id=fid, label=label, **kw),
            FieldLabel(field_id=fid, data_type=dt, is_personal_data=dt != "non_personal"))


def facts(*fields: tuple[FormField, FieldLabel], notice: str = "unclear", description: str = "",
          source: str = "google_form", sections: list[FormSection] | None = None) -> dict[str, Any]:
    ff = [f for f, _ in fields]
    for i, f in enumerate(ff):
        f.position = i
    form = NormalisedForm(source_type=SourceType(source), description_text=description, fields=ff,
                          sections=sections or [])
    sig = {"notice_text_present": Signal(name="notice_text_present", value=notice)}  # type: ignore[arg-type]
    return compute_form_facts(form, [lab for _, lab in fields], sig)


NAME = F("n", "Full name", "full_name")
EMAIL = F("e", "Email address", "email", input_type="email")
PHONE = F("p", "Mobile number", "phone", input_type="phone")


def test_has_personal_data_file_upload_and_source() -> None:
    assert facts(NAME)["has_personal_data"] is True
    assert facts(F("x", "T-shirt size"))["has_personal_data"] is False
    up = facts(F("u", "Upload your photo", "photo", input_type="file_upload"), source="paper")
    assert up["has_file_upload"] is True and up["source_type"] == "paper"
    assert facts(NAME)["has_file_upload"] is False


def test_notice_itemises_all_fields() -> None:
    desc = "Privacy notice: we collect your name and email address to send your entry pass."
    assert facts(NAME, EMAIL, notice="true", description=desc)["notice_itemises_all_fields"] is True
    assert facts(NAME, EMAIL, PHONE, notice="true", description=desc)["notice_itemises_all_fields"] is False
    assert facts(NAME, EMAIL, notice="false", description=desc)["notice_itemises_all_fields"] is False
    assert facts(NAME, EMAIL, notice="unclear", description=desc)["notice_itemises_all_fields"] is UNKNOWN
    assert facts(NAME, notice="true", description="")["notice_itemises_all_fields"] is False
    hi = "सूचना: हम आपका नाम और मोबाइल नंबर लेते हैं।"
    assert facts(NAME, PHONE, notice="true", description=hi)["notice_itemises_all_fields"] is True
    in_section = [FormSection(title="Privacy", text="We collect your full name and mobile number.")]
    assert facts(NAME, PHONE, notice="true", sections=in_section)["notice_itemises_all_fields"] is True


def test_age_question() -> None:
    assert facts(F("a", "Age group", "age_or_age_band"))["has_age_question"] is True
    assert facts(F("a", "Are you 18 or older?", options=["Yes", "No"]))["has_age_question"] is True
    assert facts(F("a", "I confirm I am above 18"))["has_age_question"] is True
    assert facts(F("a", "क्या आपकी आयु 18 वर्ष या उससे अधिक है?"))["has_age_question"] is True
    assert facts(F("d", "Date of birth", "date_of_birth"))["has_age_question"] is False
    assert facts(NAME)["has_age_question"] is False


def test_guardian_consent() -> None:
    yes = F("g", "I am the parent or guardian and I give consent for my child to take part", input_type="checkbox",
            is_consent_control=True)
    assert facts(yes)["has_guardian_consent"] is True
    assert facts(F("g", "अभिभावक की सहमति", input_type="checkbox"))["has_guardian_consent"] is True
    assert facts(F("g", "Parent's email", "parent_guardian_details",
                   help_text="We will ask your parent for consent"))["has_guardian_consent"] is True
    assert facts(F("g", "Father's name", "parent_guardian_details"))["has_guardian_consent"] is False
    assert facts(F("c", "I agree to the terms", is_consent_control=True))["has_guardian_consent"] is False


def test_prechecked_consent() -> None:
    ticked = F("c", "I agree to receive updates", input_type="checkbox", is_consent_control=True, prechecked=True)
    unticked = F("c", "I agree to receive updates", input_type="checkbox", is_consent_control=True)
    assert facts(ticked)["has_prechecked_consent"] is True
    assert facts(unticked)["has_prechecked_consent"] is False
    assert facts(F("x", "Send me marketing offers", prechecked=True))["has_prechecked_consent"] is True


def test_bundled_consent() -> None:
    bundled = F("c", "I agree to the terms and conditions and to receive promotional offers",
                input_type="checkbox", is_consent_control=True, required=True)
    assert facts(bundled)["has_bundled_consent"] is True
    in_help = F("c", "I accept the rules", input_type="checkbox", required=True,
                help_text="By ticking this you also allow us to share your details with sponsors.")
    assert facts(in_help)["has_bundled_consent"] is True
    separate = F("c", "Consent", input_type="checkbox", is_consent_control=True,
                 options=["I agree to the terms and conditions", "Send me marketing emails"])
    assert facts(separate)["has_bundled_consent"] is False
    assert facts(F("c", "I agree to the terms and conditions", is_consent_control=True))["has_bundled_consent"] is False
    not_consent = F("x", "Which sponsor offers interest you?", options=["Food", "Merch"])
    assert facts(not_consent)["has_bundled_consent"] is False


def test_tracking_optin() -> None:
    assert facts(F("t", "Show me personalised ads", input_type="checkbox"))["has_tracking_optin"] is True
    assert facts(F("t", "Updates", options=["Event news", "Marketing emails"]))["has_tracking_optin"] is True
    assert facts(F("t", "Allow us to track your location"))["has_tracking_optin"] is True
    assert facts(F("t", "Which track will you join?", options=["AI", "Web"]))["has_tracking_optin"] is False
    assert facts(NAME)["has_tracking_optin"] is False


def _stated(field: tuple[FormField, FieldLabel], description: str = "") -> bool:
    f, lab = field
    form = NormalisedForm(source_type=SourceType.google_form, description_text=description, fields=[f])
    return field_purpose_stated(form, f, lab)


def test_field_purpose_stated() -> None:
    assert _stated(F("p", "Phone", "phone", help_text="We will use this to send schedule changes.")) is True
    assert _stated(F("p", "Phone", "phone", help_text="Used to call you if the venue changes")) is True
    assert _stated(F("p", "फ़ोन नंबर", "phone", help_text="कार्यक्रम की सूचना भेजने के लिए")) is True
    assert _stated(F("p", "फ़ोन नंबर", "phone", help_text="ताकि हम आपसे संपर्क कर सकें")) is True
    assert _stated(F("p", "Phone number", "phone"), "We will use your phone number so that we can text you.") is True
    assert _stated(F("p", "Mobile", "phone"), "Your phone is used to send match updates.") is True
    assert _stated(F("p", "Phone number", "phone"), "We will use your email to send passes.") is False
    assert _stated(F("p", "Phone number", "phone")) is False
    assert _stated(F("a", "Aadhaar number", "aadhaar_number", help_text="12-digit number")) is False
    assert _stated(F("e", "Email", "email", help_text="Your entry pass will be emailed here.")) is True
