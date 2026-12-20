"""Schemas for the CHECK step: purposes, necessity, rules, findings and reports.

Pass/fail is decided ONLY by the rule engine evaluating rules/*.yaml - never by an LLM.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.classify import DataType, FieldLabel, Signal
from app.schemas.form import NormalisedForm


class Purpose(StrEnum):
    event_registration = "event_registration"
    competition_or_hackathon = "competition_or_hackathon"
    admission_application = "admission_application"
    coaching_enquiry = "coaching_enquiry"
    course_enrolment = "course_enrolment"
    patient_intake = "patient_intake"
    appointment_booking = "appointment_booking"
    job_or_internship_application = "job_or_internship_application"
    club_membership = "club_membership"
    newsletter_signup = "newsletter_signup"
    feedback_survey = "feedback_survey"
    volunteer_signup = "volunteer_signup"
    contact_enquiry = "contact_enquiry"
    other = "other"


class OrgType(StrEnum):
    """Organisation types. Some map to Fourth Schedule (Rule 12) classes - see rules/exemptions.yaml."""

    educational_institution = "educational_institution"  # college / university / school
    coaching_centre = "coaching_centre"
    clinical_establishment = "clinical_establishment"  # clinic, hospital, mental health establishment
    healthcare_professional = "healthcare_professional"
    allied_healthcare_professional = "allied_healthcare_professional"
    creche_or_daycare = "creche_or_daycare"
    child_transport = "child_transport"
    shop_or_small_business = "shop_or_small_business"
    student_club = "student_club"
    event_organiser = "event_organiser"
    startup = "startup"
    ngo = "ngo"
    other = "other"


class Necessity(StrEnum):
    needed = "needed"
    conditional = "conditional"  # unresolved: waiting for the user's yes/no answer
    excessive = "excessive"
    not_applicable = "not_applicable"  # non-personal field


class FixAction(StrEnum):
    keep = "keep"
    remove = "remove"
    make_optional = "make_optional"
    replace = "replace"  # type: ignore[assignment]  # enum member named like str.replace
    state_purpose = "state_purpose"
    justify = "justify"


class SuggestedFieldFix(BaseModel):
    action: FixAction = FixAction.keep
    replacement_label: str | None = None
    replacement_label_hi: str | None = None
    replacement_input_type: str | None = None
    replacement_options: list[str] = Field(default_factory=list)
    note_en: str = ""


class FieldNecessity(BaseModel):
    field_id: str
    data_type: DataType
    matrix_necessity: Necessity  # what purposes.yaml says before answers
    final_necessity: Necessity  # after applying the user's answer (if any)
    reason_en: str = ""
    reason_hi: str = ""
    question_en: str | None = None  # present for conditional items
    question_hi: str | None = None
    answer: bool | None = None
    is_high_risk: bool = False
    fix: SuggestedFieldFix = Field(default_factory=SuggestedFieldFix)


# ---- Rules -------------------------------------------------------------------


class RuleRef(BaseModel):
    instrument: str  # "DPDP Act 2023" | "DPDP Rules 2025"
    provision: str  # "Section 6(1)" | "Rule 3" | "Fourth Schedule"
    note: str = ""


Level = Literal["must", "should", "advisory"]
Scope = Literal["form", "field"]


class RuleFix(BaseModel):
    action: str  # e.g. add_notice_section, remove_field, add_contact_block ...
    slot: str | None = None
    group: str = "other"  # report grouping key: notice | contact | erasure | consent | children | field
    label_en: str = ""
    label_hi: str = ""


class Rule(BaseModel):
    id: str
    title: str
    title_hi: str = ""
    refs: list[RuleRef]
    level: Level
    scope: Scope
    applies_if: str = "true"
    check: str
    message_en: str
    message_hi: str = ""
    # Hindi is drafted, then reviewed by a Hindi-speaking team member; UI shows "Review translation" until then.
    message_hi_status: Literal["draft_needs_review", "reviewed"] = "draft_needs_review"
    fix: RuleFix
    effective_from: date
    verified_by: str | None = None
    version: int = 1
    anchor_data_types: list[DataType] = Field(default_factory=list)  # form rules shown on these fields
    rationale: str = ""  # plain-English why (not legal text)


class Exemption(BaseModel):
    id: str
    title: str
    refs: list[RuleRef]
    affects_rules: list[str]
    applies_if: str
    note_en: str
    note_hi: str = ""
    verified_by: str | None = None


class InfoNote(BaseModel):
    id: str
    title: str
    refs: list[RuleRef]
    applies_if: str
    note_en: str
    note_hi: str = ""
    verified_by: str | None = None


# ---- Check inputs/outputs ----------------------------------------------------


class CheckContext(BaseModel):
    """Everything the engine needs. Built from a scan + the user's review answers."""

    form: NormalisedForm
    labels: list[FieldLabel]
    signals: dict[str, Signal]
    purpose: Purpose
    org_type: OrgType = OrgType.other
    # Answers to conditional-necessity questions, keyed by field_id.
    necessity_answers: dict[str, bool] = Field(default_factory=dict)
    # Answers to context questions, e.g. {"audience_may_include_children": True, "responses_digitised": True}
    context_answers: dict[str, bool] = Field(default_factory=dict)
    # Per-field purpose text the user typed (used by R-FIELD-PURPOSE + notice). field_id -> text
    field_purposes: dict[str, str] = Field(default_factory=dict)
    as_of: date | None = None


FindingResult = Literal["pass", "fail", "unclear", "check_exemption", "not_applicable", "note"]


class Finding(BaseModel):
    rule_id: str
    title: str
    scope: Scope | Literal["note"]
    field_id: str | None = None  # set for field rules (and anchored form rules)
    result: FindingResult
    level: Level | Literal["info"]
    refs: list[RuleRef]
    message_en: str
    message_hi: str = ""
    message_hi_status: str = "draft_needs_review"
    fix: RuleFix | None = None
    deduction: int = 0
    exemption_id: str | None = None
    exemption_note: str | None = None
    verified: bool = False
    effective_from: date | None = None
    group: str = "other"
    details: dict[str, Any] = Field(default_factory=dict)


class ScoreLine(BaseModel):
    rule_id: str
    level: str
    failures: int
    counted: int  # after the per-rule cap for field rules
    deduction: int


class FieldRow(BaseModel):
    field_id: str
    position: int
    label: str
    input_type: str
    data_type: DataType
    is_personal_data: bool
    label_source: str
    necessity: FieldNecessity | None = None
    status: Literal["ok", "flag", "remove", "unclear", "info"]
    findings: list[Finding] = Field(default_factory=list)


class FormGroup(BaseModel):
    group: str
    title_en: str
    title_hi: str = ""
    status: Literal["ok", "flag", "unclear", "info"]
    fix_label_en: str = ""
    findings: list[Finding] = Field(default_factory=list)


class ReportCounts(BaseModel):
    issues: int = 0  # failed findings (rows with at least one fail), see engine docs
    field_issues: int = 0
    form_issues: int = 0
    unclear: int = 0
    check_exemption: int = 0
    notes: int = 0
    failed_rules: int = 0


class CheckReport(BaseModel):
    score: int
    score_label: str = "Readiness score (against DPDP Lens's rule list)"
    breakdown: list[ScoreLine]
    findings: list[Finding]
    field_rows: list[FieldRow]
    form_groups: list[FormGroup]
    notes: list[Finding]
    counts: ReportCounts
    necessity: list[FieldNecessity]
    open_questions: list[dict[str, Any]] = Field(default_factory=list)
    rules_version: str
    duties_effective_from: date
    disclaimer: str = "DPDP Lens is a compliance aid, not legal advice."
