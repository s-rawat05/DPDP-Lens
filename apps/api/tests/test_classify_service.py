"""Tests for app.classify.service with a FakeLLM (no network)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.classify.keyword_fallback import classify_keywords
from app.classify.service import (
    DISAGREE_NOTE,
    FALLBACK_WARNING,
    NO_QUOTE_NOTE,
    classify_form,
    suggest_purpose,
)
from app.core.config import REPO_ROOT
from app.llm.cache import MemoryCache
from app.llm.client import LLMError
from app.schemas.check import Purpose
from app.schemas.classify import ALL_SIGNAL_NAMES, LLM_SIGNAL_NAMES, DataType, LabelSource
from app.schemas.form import NormalisedForm, SourceType

GOLDEN_TYPES = {"f1": "full_name", "f2": "email", "f3": "phone", "f4": "date_of_birth",
                "f5": "institution_name", "f6": "aadhaar_number", "f7": "non_personal", "f8": "non_personal"}
AUDIENCE_QUOTE = "open to school and college students"


def golden_form() -> NormalisedForm:
    data = json.loads((REPO_ROOT / "fixtures" / "fest_registration_form.json").read_text(encoding="utf-8"))
    return NormalisedForm.model_validate(data["form"]).with_hash()


def payload(types: dict[str, str] | None = None, confidence: float = 0.9,
            signals: dict[str, tuple[bool, str | None]] | None = None) -> dict[str, Any]:
    types = GOLDEN_TYPES if types is None else types
    sigs = {name: {"value": False, "evidence": None} for name in LLM_SIGNAL_NAMES}
    sigs["audience_may_include_children"] = {"value": True, "evidence": AUDIENCE_QUOTE}
    for name, (value, evidence) in (signals or {}).items():
        sigs[name] = {"value": value, "evidence": evidence}
    return {
        "fields": [{"field_id": fid, "data_type": dt, "is_personal_data": dt != "non_personal",
                    "confidence": confidence, "reason": "AI reason"} for fid, dt in types.items()],
        "form_signals": sigs,
    }


class FakeLLM:
    """Behaves like a real client: validates raw JSON with the schema, LLMError if invalid."""

    name = "fake/test-model"

    def __init__(self, result: dict[str, Any] | str | Exception) -> None:
        self.result = result
        self.calls = 0

    def structured(self, *, system: str, user: str, schema: type, max_tokens: int = 4000) -> Any:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        raw = self.result if isinstance(self.result, str) else json.dumps(self.result)
        try:
            return schema.model_validate_json(raw)
        except ValidationError:
            raise LLMError("The AI model did not return a valid answer.") from None

    def text(self, *, system: str, user: str, max_tokens: int = 1500) -> str:
        return ""


def test_without_llm_equals_keyword_result() -> None:
    form = golden_form()
    result = classify_form(form)
    assert result == classify_keywords(form)
    assert result.classifier == "keyword" and result.warnings == []


def test_happy_path() -> None:
    form = golden_form()
    result = classify_form(form, llm=FakeLLM(payload()))
    assert result.classifier == "llm:fake/test-model"
    assert result.warnings == []
    assert {f.field_id: f.data_type.value for f in result.fields} == GOLDEN_TYPES
    assert all(f.label_source == LabelSource.ai for f in result.fields)
    assert set(result.signals) == set(ALL_SIGNAL_NAMES)
    audience = result.signals["audience_may_include_children"]
    assert (audience.value, audience.source, audience.evidence) == ("true", "both", AUDIENCE_QUOTE)
    assert result.signals["notice_text_present"].value == "false"
    assert result.signals["notice_text_present"].source == "both"
    for name in ("language_option", "grievance_info"):
        assert result.signals[name].source == "keyword" and result.signals[name].value == "false"


def test_low_confidence_ai_label_keeps_keyword_label() -> None:
    form = golden_form()
    types = {**GOLDEN_TYPES, "f6": "other_personal"}
    result = classify_form(form, llm=FakeLLM(payload(types, confidence=0.3)))
    f6 = next(f for f in result.fields if f.field_id == "f6")
    assert f6.data_type == DataType.aadhaar_number and f6.label_source == LabelSource.keyword


def test_confident_ai_label_wins_and_missing_field_falls_back() -> None:
    types = {k: v for k, v in GOLDEN_TYPES.items() if k != "f3"}
    types["f7"] = "other_personal"
    result = classify_form(golden_form(), llm=FakeLLM(payload(types)))
    by_id = {f.field_id: f for f in result.fields}
    assert by_id["f7"].data_type == DataType.other_personal and by_id["f7"].label_source == LabelSource.ai
    assert by_id["f7"].is_personal_data is True
    assert by_id["f3"].data_type == DataType.phone and by_id["f3"].label_source == LabelSource.keyword


@pytest.mark.parametrize("bad", [
    payload({**GOLDEN_TYPES, "f1": "definitely_compliant"}),  # off-enum data type
    payload({**GOLDEN_TYPES, "f99": "email"}),  # field that is not on the form
    {"fields": [], "form_signals": {"notice_text_present": {"value": "yes"}}},  # wrong shape
    "not json at all",
    RuntimeError("provider exploded"),
    ValidationError.from_exception_data("x", []),  # a raw schema error from a misbehaving client
])
def test_any_llm_failure_falls_back_with_warning(bad: Any) -> None:
    form = golden_form()
    result = classify_form(form, llm=FakeLLM(bad))
    assert result.warnings == [FALLBACK_WARNING]
    assert result.classifier == "keyword"
    assert result.fields == classify_keywords(form).fields
    assert all(f.label_source == LabelSource.keyword for f in result.fields)


def test_duplicate_field_ids_fall_back() -> None:
    p = payload()
    p["fields"].append(dict(p["fields"][0]))
    assert classify_form(golden_form(), llm=FakeLLM(p)).warnings == [FALLBACK_WARNING]


@pytest.mark.parametrize("evidence", [
    "We follow the DPDP Act fully. See our privacy notice.", None, "fes", "Seats are limited, register early",
])
def test_true_claim_without_verbatim_quote_becomes_false(evidence: str | None) -> None:
    llm = FakeLLM(payload(signals={"notice_text_present": (True, evidence)}))
    sig = classify_form(golden_form(), llm=llm).signals["notice_text_present"]
    assert sig.value == "false"
    assert sig.llm_value is False and sig.keyword_value is False
    assert sig.evidence is None and sig.note == NO_QUOTE_NOTE


def test_disagreement_becomes_unclear() -> None:
    # The AI quotes real form text but the keyword detector sees no purpose statement.
    quote = "Seats are limited, so register early!"
    sig = classify_form(golden_form(), llm=FakeLLM(payload(signals={"purpose_stated": (True, quote)}))).signals[
        "purpose_stated"]
    assert (sig.value, sig.llm_value, sig.keyword_value) == ("unclear", True, False)
    assert sig.note == DISAGREE_NOTE and sig.evidence == quote

    # The detector sees a child audience but the AI says no.
    sig = classify_form(golden_form(), llm=FakeLLM(payload(signals={"audience_may_include_children": (False, None)})))
    audience = sig.signals["audience_may_include_children"]
    assert (audience.value, audience.llm_value, audience.keyword_value) == ("unclear", False, True)
    assert audience.evidence == "school and college students"


def test_ai_reason_is_sanitised() -> None:
    p = payload()
    p["fields"][0]["reason"] = "<script>alert(1)</script> name field"
    f1 = classify_form(golden_form(), llm=FakeLLM(p)).fields[0]
    assert "<" not in f1.reason and ">" not in f1.reason


def test_cache_hit_skips_the_model() -> None:
    form, cache = golden_form(), MemoryCache()
    first = FakeLLM(payload())
    a = classify_form(form, llm=first, cache=cache)
    assert first.calls == 1 and len(cache) == 1
    broken = FakeLLM(RuntimeError("must not be called"))
    broken.name = first.name
    b = classify_form(form, llm=broken, cache=cache)
    assert broken.calls == 0 and a == b


def test_cache_entry_that_does_not_fit_is_ignored() -> None:
    form, cache = golden_form(), MemoryCache()
    classify_form(form, llm=FakeLLM(payload()), cache=cache)
    renamed = form.model_copy(deep=True)
    renamed.fields[0].field_id = "new-id"  # same structure hash, different field ids
    llm = FakeLLM(payload({"new-id": "full_name"}))
    result = classify_form(renamed, llm=llm, cache=cache)
    assert llm.calls == 1 and result.warnings == []


def test_broken_cache_does_not_break_classification() -> None:
    class BrokenCache:
        def get(self, key: str) -> str | None:
            raise ConnectionError("db down")

        def set(self, key: str, value: str) -> None:
            raise ConnectionError("db down")

    result = classify_form(golden_form(), llm=FakeLLM(payload()), cache=BrokenCache())
    assert result.classifier == "llm:fake/test-model" and result.warnings == []


def test_cache_key_uses_structure_hash_even_if_missing() -> None:
    form, cache = golden_form(), MemoryCache()
    form.structure_hash = ""
    classify_form(form, llm=FakeLLM(payload()), cache=cache)
    assert len(cache) == 1


@pytest.mark.parametrize(("title", "description", "expected"), [
    ("TechnoFest 2026 - Participant Registration (sample)", "", Purpose.event_registration),
    ("Untitled", "Register for TechnoFest 2026, a two-day tech fest.", Purpose.event_registration),
    ("Hackathon 2026 registration", "", Purpose.competition_or_hackathon),
    ("Admission enquiry 2027", "", Purpose.admission_application),
    ("Coaching enquiry", "", Purpose.coaching_enquiry),
    ("Patient intake form", "", Purpose.patient_intake),
    ("Book an appointment", "", Purpose.appointment_booking),
    ("Summer internship application", "", Purpose.job_or_internship_application),
    ("Coding club membership", "", Purpose.club_membership),
    ("Subscribe to our newsletter", "", Purpose.newsletter_signup),
    ("Event feedback survey", "", Purpose.feedback_survey),
    ("Volunteer sign-up for TechFest", "", Purpose.volunteer_signup),
    ("Contact us", "", Purpose.contact_enquiry),
    ("Python course enrolment", "", Purpose.course_enrolment),
    ("प्रवेश फ़ॉर्म", "", Purpose.admission_application),
    ("Untitled form", "Please answer the questions.", None),
])
def test_suggest_purpose(title: str, description: str, expected: Purpose | None) -> None:
    form = NormalisedForm(source_type=SourceType.google_form, title=title, description_text=description)
    assert suggest_purpose(form) == expected
