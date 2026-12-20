"""Tests for app.rules.form_facts (deterministic EN + HI form facts)."""

from __future__ import annotations

from typing import Any

import pytest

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
    # Help text that promises to ask a parent is not the parent's consent (no control to give it with).
    assert facts(F("g", "Parent's email", "parent_guardian_details",
                   help_text="We will ask your parent for consent"))["has_guardian_consent"] is False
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


# ---- Guardian consent needs a control, not an explanation ---------------------------------------

def _guardian(*fields: tuple[FormField, FieldLabel], description: str = "") -> bool:
    return bool(facts(*fields, description=description)["has_guardian_consent"])


GUARDIAN_NAME = F("pg", "Parent or guardian name (for under-18 applicants)", "parent_guardian_details",
                  help_text="A parent or guardian has to agree before a minor can take part.")


def test_guardian_consent_not_from_help_or_description_text() -> None:
    assert _guardian(GUARDIAN_NAME) is False
    assert _guardian(NAME, description="Parental consent is required; a guardian must agree for under-18s.") is False
    assert _guardian(F("pg", "अभिभावक का नाम", "parent_guardian_details",
                       help_text="18 वर्ष से कम आयु के प्रतिभागियों के लिए अभिभावक की सहमति आवश्यक है")) is False
    # a parent detail plus a consent tick box that is not the parent's
    assert _guardian(GUARDIAN_NAME, F("c", "I agree to the event rules", input_type="checkbox",
                                      is_consent_control=True)) is False


def test_guardian_consent_control() -> None:
    tick = F("c", "I, the parent/guardian, agree that my child may join the trip", input_type="checkbox",
             is_consent_control=True, options=["I agree"])
    assert _guardian(GUARDIAN_NAME, tick) is True
    assert _guardian(F("c", "Parental consent", input_type="checkbox", options=["Given"])) is True
    assert _guardian(F("c", "Does your parent or guardian consent to you joining?", input_type="choice",
                       options=["Yes", "No"])) is True
    assert _guardian(F("c", "I consent to my ward's admission application being processed", input_type="checkbox",
                       is_consent_control=True)) is True
    assert _guardian(F("c", "मैं अपने बच्चे की भागीदारी के लिए अभिभावक के रूप में सहमति देता/देती हूँ",
                       input_type="checkbox")) is True
    assert _guardian(F("c", "मैं अनुमति देता हूँ कि मेरे बच्चे की फ़ोटो ली जाए", input_type="checkbox")) is True
    sign = F("s", "Signature of parent/guardian (I give my consent)", "signature", input_type="other")
    assert _guardian(sign) is True


def test_guardian_words_in_other_senses_are_not_guardian_consent() -> None:
    assert _guardian(F("c", "I agree to share my details with the parent company", input_type="checkbox",
                       is_consent_control=True)) is False
    assert _guardian(F("s", "Parent's signature", "signature", input_type="other")) is False
    assert _guardian(F("t", "Parent consent (write yes or no)", "other_personal")) is False  # not a control


# ---- Field purpose in plain words (EN + HI) ----------------------------------------------------

@pytest.mark.parametrize(("label", "help_text"), [
    ("Upload your CV", "Used only to assess your application."),
    ("Upload your portfolio", "Used solely for judging your entry."),
    ("Phone", "We will call you only if the schedule changes."),
    ("Mobile", "We'll only text you if your slot moves."),
    ("Phone", "If you prefer a call back."),
    ("WhatsApp number", "If you would like a reminder on the day."),
    ("Your email (optional, only if you want a reply)", ""),
    ("Alternate email", "Only when you ask us to copy someone in."),
    ("LinkedIn or GitHub profile", "We look at your projects when shortlisting."),
    ("Portfolio link", "Our panel checks it when reviewing applications."),
    ("Phone", "So that our volunteers can reach you at the venue."),
    ("Student ID", "To verify that you are enrolled."),
    ("Instagram handle", "To shortlist creators for the campaign."),
    ("मोबाइल नंबर (व्हाट्सएप)", "क्लब के व्हाट्सएप ग्रुप में जोड़ने के लिए"),
    ("फ़ोन नंबर", "आपको टीम की सूचना देने के लिए"),
    ("ईमेल", "प्रमाणपत्र भेजने के लिए उपयोग किया जाएगा"),
    ("लेनदेन आईडी", "भुगतान की पुष्टि के लिए"),
    ("फ़ोन नंबर", "हम आपको केवल तभी कॉल करेंगे जब कार्यक्रम बदलेगा"),
    ("ईमेल (वैकल्पिक)", "यदि आप जवाब चाहते हैं"),
])
def test_field_purpose_plain_wording(label: str, help_text: str) -> None:
    assert _stated(F("x", label, "phone", help_text=help_text)) is True


@pytest.mark.parametrize(("label", "help_text"), [
    ("Hostel room number", "Fill only if applicable."),
    ("Phone (if you want)", ""),
    ("Alternate phone", "Optional"),
    ("Anything else to add?", ""),
    ("मोबाइल नंबर (यदि आप चाहें)", ""),
    ("अभिभावक का नाम", "केवल 18 वर्ष से कम आयु के प्रतिभागियों के लिए"),
    ("छात्रावास कक्ष संख्या", "केवल तभी भरें जब आप छात्रावास में रहते हैं"),
])
def test_conditions_and_optional_markers_are_not_purposes(label: str, help_text: str) -> None:
    assert _stated(F("x", label, "phone", help_text=help_text)) is False


def test_field_purpose_from_form_text_stays_anchored_to_the_field() -> None:
    desc = "We will call you only if the venue changes. Questions? Write to fest@example.org"
    assert _stated(F("p", "Phone number", "phone"), desc) is True
    assert _stated(F("e", "Email", "email"), desc) is False  # the sentence is about calls, not email
    hi = "कार्यक्रम बदलने पर हम आपको केवल तभी कॉल करेंगे। फ़ोन नंबर ग्रुप में जोड़ने के लिए लिया जाता है।"
    assert _stated(F("p", "फ़ोन नंबर", "phone"), hi) is True
    assert _stated(F("r", "रोल नंबर", "roll_or_enrolment_no"), hi) is False
    # "कॉलेज" (college) is not "कॉल" (call): a college sentence says nothing about the phone number
    assert _stated(F("p", "फ़ोन नंबर", "phone"), "कॉलेज का नाम प्रमाणपत्र छापने के लिए लिया जाता है।") is False


# ---- Tracking: personalised offers / recommendations ----------------------------------------------

@pytest.mark.parametrize("label", [
    "Send the student personalised offers based on their test performance",
    "Show my child personalized batch recommendations based on their quiz activity",
    "Get course suggestions according to your practice-test scores",
    "Would you like us to send you offers and discounts?",
    "Send my ward promotions about new batches",
    "प्रदर्शन के आधार पर पाठ्यक्रम ऑफ़र भेजें",
    "हमें आपको ऑफ़र भेजने दें",
])
def test_tracking_optin_personalised_offers(label: str) -> None:
    assert facts(F("t", label, input_type="checkbox", is_consent_control=True))["has_tracking_optin"] is True


@pytest.mark.parametrize("label", [
    "Which of our course offers interest you?",
    "Selection is based on your performance in round 1",
    "चयन प्रदर्शन के आधार पर होगा",
    "Personalised message for the birthday card",
])
def test_not_tracking_optin(label: str) -> None:
    assert facts(F("t", label))["has_tracking_optin"] is False
