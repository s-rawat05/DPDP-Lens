"""Tests for app.classify.detectors (EN + HI, positives and negatives)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from app.classify.detectors import detect_signals
from app.classify.evidence import quote_in_form
from app.core.config import REPO_ROOT
from app.schemas.classify import ALL_SIGNAL_NAMES
from app.schemas.form import FormField, FormLink, FormSection, InputType, NormalisedForm, SourceType


def golden_form() -> NormalisedForm:
    data = json.loads((REPO_ROOT / "fixtures" / "fest_registration_form.json").read_text(encoding="utf-8"))
    return NormalisedForm.model_validate(data["form"])


def make_form(description: str = "", *, fields: list[FormField] | None = None, links: list[str] | None = None,
              title: str = "Registration (sample)", section: str = "") -> NormalisedForm:
    return NormalisedForm(
        source_type=SourceType.website, title=title, description_text=description,
        sections=[FormSection(title="", text=section)] if section else [],
        fields=fields or [FormField(field_id="f1", label="Full name")],
        links=[FormLink(text=t, href="https://example.org/x") for t in (links or [])],
    )


def test_golden_fixture_signals() -> None:
    signals = detect_signals(golden_form())
    assert set(signals) == set(ALL_SIGNAL_NAMES)
    assert {k: v for k, (v, _) in signals.items()} == {
        "notice_text_present": False, "purpose_stated": False, "withdrawal_means": False,
        "rights_and_complaint_info": False, "contact_person": False, "retention_or_deletion_date": False,
        "audience_may_include_children": True, "marketing_or_tracking_optin": False,
        "language_option": False, "grievance_info": False,
    }
    assert signals["audience_may_include_children"][1] == "school and college students"
    assert all(ev is None for v, ev in signals.values() if not v)


CONSENT = "consent"  # marker: put the text on a consent checkbox instead of the description

POSITIVES: list[tuple[str, Any]] = [
    ("notice_text_present", "Please read our Privacy Notice before you register."),
    ("notice_text_present", {"links": ["Privacy Policy"]}),
    ("notice_text_present", "How we use your data: we use your email only to send your pass."),
    ("notice_text_present", "कृपया पंजीकरण से पहले हमारी गोपनीयता सूचना पढ़ें।"),
    ("purpose_stated", "We collect your name and email to send you the entry pass."),
    ("purpose_stated", "Your information will be used only for event communication."),
    ("purpose_stated", "Purpose of this form: to register participants."),
    ("purpose_stated", "आपकी जानकारी का उपयोग केवल कार्यक्रम की सूचना भेजने के लिए किया जाएगा।"),
    ("withdrawal_means", "You can withdraw your consent at any time by writing to us."),
    ("withdrawal_means", {CONSENT: "I agree to receive updates. Unsubscribe at any time."}),
    ("withdrawal_means", "आप कभी भी अपनी सहमति वापस ले सकते हैं।"),
    ("rights_and_complaint_info", "You have the right to access, correct or erase your data."),
    ("rights_and_complaint_info", "You may complain to the Data Protection Board of India."),
    ("rights_and_complaint_info", "आपको अपनी जानकारी में सुधार करने का अधिकार है।"),
    ("rights_and_complaint_info", "आप डेटा संरक्षण बोर्ड में शिकायत कर सकते हैं।"),
    ("contact_person", "For any queries, contact Riya Sharma at riya.sharma@example.org"),
    ("contact_person", "Questions? Call 98765 43210."),
    ("contact_person", "Our Data Protection Officer can be reached at dpo@example.org."),
    ("contact_person", "Write to our DPO."),
    ("contact_person", "किसी भी प्रश्न के लिए संपर्क करें: fest@example.org"),
    ("retention_or_deletion_date", "All responses will be deleted within 30 days after the fest."),
    ("retention_or_deletion_date", "We will delete your data after the event ends."),
    ("retention_or_deletion_date", "Data is retained until 31 March 2027."),
    ("retention_or_deletion_date", "आपकी जानकारी कार्यक्रम के 30 दिन बाद हटा दी जाएगी।"),
    ("audience_may_include_children", "Open to students of classes 6 to 12."),
    ("audience_may_include_children", "Participants aged 10-16 years can apply."),
    ("audience_may_include_children", "If you are under 18, a parent must sign."),
    ("audience_may_include_children", "यह प्रतियोगिता कक्षा 6 से 12 के छात्रों के लिए है।"),
    ("audience_may_include_children", "बच्चों के लिए चित्रकला प्रतियोगिता"),
    ("audience_may_include_children", "स्कूल के छात्र भी भाग ले सकते हैं।"),
    ("audience_may_include_children", {"fields": [FormField(field_id="c", label="Which class are you in?",
                                                            input_type=InputType.choice,
                                                            options=["Class 6", "Class 7", "Class 8"])]}),
    ("audience_may_include_children", {"fields": [FormField(field_id="c", label="Are you under 18?")]}),
    ("marketing_or_tracking_optin", {CONSENT: "Yes, send me promotional messages about future events"}),
    ("marketing_or_tracking_optin", "We use cookies for analytics and personalised ads."),
    ("marketing_or_tracking_optin", {CONSENT: "I agree to receive offers and newsletters"}),
    ("marketing_or_tracking_optin", {CONSENT: "मुझे प्रचार संदेश भेजें"}),
    ("language_option", "This notice is also available in Hindi."),
    ("language_option", "यह सूचना हिंदी में भी उपलब्ध है।"),
    ("language_option", {"title": "पंजीकरण फ़ॉर्म / Registration Form", "fields": [
        FormField(field_id="a", label="पूरा नाम / Full name"),
        FormField(field_id="b", label="पिता का नाम / Father's name"),
        FormField(field_id="c", label="मोबाइल नंबर / Mobile number")]}),
    ("grievance_info", "Grievance Officer: Mr. A. Kumar, grievance@example.org"),
    ("grievance_info", "We will respond to your request within 30 days."),
    ("grievance_info", "शिकायत अधिकारी: श्री ए. कुमार"),
]

NEGATIVES: list[tuple[str, Any]] = [
    ("notice_text_present", "We respect your privacy."),
    ("notice_text_present", {"links": ["Privacy"]}),
    ("notice_text_present", "हम आपकी निजता का सम्मान करते हैं।"),
    ("purpose_stated", "Register now for the fest!"),
    ("purpose_stated", {"fields": [FormField(field_id="e", label="Email", help_text="Your entry pass will be emailed here.")]}),
    ("purpose_stated", "जल्दी पंजीकरण करें!"),
    ("withdrawal_means", "Withdrawals from the event are not refunded."),
    ("withdrawal_means", {CONSENT: "I consent to the terms"}),
    ("rights_and_complaint_info", "All rights reserved."),
    ("rights_and_complaint_info", "सर्वाधिकार सुरक्षित।"),
    ("contact_person", {"fields": [FormField(field_id="p", label="Contact number", input_type=InputType.phone),
                                   FormField(field_id="e", label="Email address", input_type=InputType.email)]}),
    ("contact_person", "We will contact you by email."),
    ("contact_person", "Passes are mailed from noreply@example.org"),
    ("retention_or_deletion_date", "You can ask us to delete your data."),
    ("retention_or_deletion_date", "Seats will be kept for early registrants."),
    ("audience_may_include_children", "Open to college students aged 18 and above."),
    ("audience_may_include_children", {"fields": [FormField(field_id="n", label="Number of children")]}),
    ("audience_may_include_children", {"fields": [FormField(field_id="n", label="Class 10 percentage")]}),
    ("audience_may_include_children", "केवल 18 वर्ष या उससे अधिक आयु के प्रतिभागी।"),
    ("marketing_or_tracking_optin", "Rate our marketing workshop."),
    ("marketing_or_tracking_optin", "कार्यक्रम का समय सुबह 10 बजे है।"),
    ("language_option", "Please write your answers in English."),
    ("language_option", {"title": "पंजीकरण फ़ॉर्म", "fields": [
        FormField(field_id="a", label="पूरा नाम"), FormField(field_id="b", label="पिता का नाम"),
        FormField(field_id="c", label="Email ID")]}),
    ("grievance_info", "Complaints about food? Talk to the volunteers."),
]


def build(case: Any) -> NormalisedForm:
    if isinstance(case, str):
        return make_form(case)
    kw = dict(case)
    if CONSENT in kw:
        kw["fields"] = [FormField(field_id="f1", label="Full name"),
                        FormField(field_id="ok", label=kw.pop(CONSENT), input_type=InputType.checkbox,
                                  is_consent_control=True)]
    return make_form(**kw)


@pytest.mark.parametrize(("signal", "case"), POSITIVES)
def test_positive(signal: str, case: Any) -> None:
    form = build(case)
    value, evidence = detect_signals(form)[signal]
    assert value is True, f"{signal} not detected in {case!r}"
    assert evidence and quote_in_form(evidence, form), evidence
    assert evidence in form.all_text()


@pytest.mark.parametrize(("signal", "case"), NEGATIVES)
def test_negative(signal: str, case: Any) -> None:
    value, evidence = detect_signals(build(case))[signal]
    assert value is False, f"{signal} wrongly detected: {evidence!r}"
    assert evidence is None


def test_short_match_evidence_expands_to_sentence() -> None:
    form = make_form("Seats are limited. Write to our DPO. Thanks!")
    assert detect_signals(form)["contact_person"] == (True, "Write to our DPO")
