"""Schemas for the CLASSIFY step.

The LLM is a *labeller*: it may only output values from these enums. It never decides
compliance and never writes legal citations. Anything off-schema is rejected.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DataType(StrEnum):
    """Must match the `types` keys in rules/taxonomy.yaml (enforced by a test)."""

    full_name = "full_name"
    email = "email"
    phone = "phone"
    postal_address = "postal_address"
    date_of_birth = "date_of_birth"
    age_or_age_band = "age_or_age_band"
    gender = "gender"
    photo = "photo"
    signature = "signature"
    aadhaar_number = "aadhaar_number"
    pan_number = "pan_number"
    other_government_id = "other_government_id"
    roll_or_enrolment_no = "roll_or_enrolment_no"
    institution_name = "institution_name"
    course_or_class = "course_or_class"
    parent_guardian_details = "parent_guardian_details"
    emergency_contact = "emergency_contact"
    health_information = "health_information"
    disability_information = "disability_information"
    bank_or_upi_details = "bank_or_upi_details"
    payment_reference = "payment_reference"
    precise_location = "precise_location"
    social_media_handle = "social_media_handle"
    religion_or_caste = "religion_or_caste"
    biometric = "biometric"
    free_text_personal = "free_text_personal"
    non_personal = "non_personal"
    other_personal = "other_personal"


class LabelSource(StrEnum):
    ai = "ai"  # LLM labeller
    keyword = "keyword"  # deterministic keyword/regex classifier
    user = "user"  # corrected by a human in the review step (always wins)


# ---- LLM output contract (exactly what the model must return) -----------------


class LLMFieldLabel(BaseModel):
    field_id: str
    data_type: DataType
    is_personal_data: bool
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(default="", max_length=200)

    @field_validator("reason")
    @classmethod
    def _max_20_words(cls, v: str) -> str:
        words = v.split()
        return " ".join(words[:20])


class LLMSignal(BaseModel):
    value: bool
    evidence: str | None = None  # must be an exact quote from the form, else value is forced false


class LLMFormSignals(BaseModel):
    notice_text_present: LLMSignal
    purpose_stated: LLMSignal
    withdrawal_means: LLMSignal
    rights_and_complaint_info: LLMSignal
    contact_person: LLMSignal
    retention_or_deletion_date: LLMSignal
    audience_may_include_children: LLMSignal
    marketing_or_tracking_optin: LLMSignal


class LLMClassification(BaseModel):
    fields: list[LLMFieldLabel]
    form_signals: LLMFormSignals


# ---- Merged result used by the rest of the pipeline ---------------------------

SignalValue = Literal["true", "false", "unclear"]

# The 8 signals the LLM may set + deterministic-only signals computed by keyword detectors.
LLM_SIGNAL_NAMES: tuple[str, ...] = (
    "notice_text_present",
    "purpose_stated",
    "withdrawal_means",
    "rights_and_complaint_info",
    "contact_person",
    "retention_or_deletion_date",
    "audience_may_include_children",
    "marketing_or_tracking_optin",
)
DETERMINISTIC_SIGNAL_NAMES: tuple[str, ...] = (
    "language_option",  # notice offered in another language (Sec 5(3), 6(3))
    "grievance_info",  # grievance mechanism / response period mentioned (Sec 8(10), 13; Rule 14)
)
ALL_SIGNAL_NAMES: tuple[str, ...] = LLM_SIGNAL_NAMES + DETERMINISTIC_SIGNAL_NAMES


class Signal(BaseModel):
    name: str
    value: SignalValue
    evidence: str | None = None
    source: Literal["llm", "keyword", "both", "user"] = "keyword"
    llm_value: bool | None = None
    keyword_value: bool | None = None
    note: str = ""  # e.g. "LLM and keyword detector disagree - please confirm"


class FieldLabel(BaseModel):
    field_id: str
    data_type: DataType
    is_personal_data: bool
    confidence: float = 0.0
    reason: str = ""
    label_source: LabelSource = LabelSource.keyword


class ClassificationResult(BaseModel):
    fields: list[FieldLabel]
    signals: dict[str, Signal]  # keyed by signal name, covers ALL_SIGNAL_NAMES
    classifier: str = "keyword"  # "keyword" | "llm:<provider>/<model>" | "llm+keyword"
    warnings: list[str] = Field(default_factory=list)
