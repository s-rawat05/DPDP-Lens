"""Pydantic models mirroring apps/web/src/api/types.ts for scans, reports, fixes, notices and
rules. Shapes identical to app.schemas.* are reused directly."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.api.models_core import ScanStatus
from app.schemas.check import (
    FieldNecessity,
    FieldRow,
    Finding,
    FormGroup,
    OrgType,
    Purpose,
    ReportCounts,
    Rule,
    RuleRef,
    ScoreLine,
)
from app.schemas.classify import DataType, LabelSource, Signal
from app.schemas.fix import FieldChange, NoticeDocument, Rule3Coverage
from app.schemas.form import FormField, FormLink, InputType, NormalisedForm, SourceType
from app.schemas.legal import Clause, ClauseHit

ContextKey = Literal["audience_may_include_children", "responses_digitised", "upload_safeguards_confirmed"]


class ReviewField(FormField):
    data_type: DataType
    is_personal_data: bool
    confidence: float
    reason: str
    label_source: LabelSource
    necessity: FieldNecessity | None
    purpose_text: str
    purpose_stated: bool


class ContextQuestion(BaseModel):
    key: ContextKey
    question_en: str
    question_hi: str
    answer: bool | None
    suggested: bool | None


class ScanEventOut(BaseModel):
    step: Literal["scan", "classify", "check", "fix", "prove"]
    state: Literal["pending", "active", "done", "waiting", "error"]
    message: str
    at: datetime


class ScanSummary(BaseModel):
    id: str
    form_id: str | None
    title: str
    source_type: SourceType
    source_url: str | None
    status: ScanStatus
    purpose: Purpose | None
    created_at: datetime
    score: int | None
    report_id: str | None
    parent_scan_id: str | None


class SiteInfo(BaseModel):
    pages_visited: int
    privacy_links: list[FormLink]
    skipped: list[str]


class ScanDetail(ScanSummary):
    org_type: OrgType
    suggested_purpose: Purpose | None
    error: str | None
    form: NormalisedForm | None
    fields: list[ReviewField]
    signals: dict[str, Signal]
    context_questions: list[ContextQuestion]
    children: list[ScanSummary]
    site: SiteInfo | None
    events: list[ScanEventOut]
    classifier: str
    warnings: list[str]
    fix_id: str | None
    monitor_enabled: bool
    sample: bool


class CreateScanBody(BaseModel):
    source_type: Literal["google_form", "website"]
    url: str = Field(min_length=4, max_length=2000)
    purpose: Purpose | None = None


class CreateScanResult(BaseModel):
    scan_id: str
    status: ScanStatus


class PatchFieldBody(BaseModel):
    data_type: DataType | None = None
    is_personal_data: bool | None = None
    label: str | None = Field(None, min_length=1, max_length=300)
    answer: bool | None = None
    purpose_text: str | None = Field(None, max_length=300)
    purpose_stated: bool | None = None


class AddFieldBody(BaseModel):
    label: str = Field(min_length=1, max_length=300)
    input_type: InputType = InputType.short_text


class PatchScanBody(BaseModel):
    purpose: Purpose | None = None
    context_answers: dict[ContextKey, bool | None] | None = None
    signal_overrides: dict[str, Literal["true", "false"]] | None = None
    add_field: AddFieldBody | None = None
    remove_field_id: str | None = Field(None, max_length=100)


class ReportIdOut(BaseModel):
    report_id: str


# ---- reports -----------------------------------------------------------------------------------


class ReportOut(BaseModel):
    id: str
    scan_id: str
    form_id: str
    form_title: str
    source_type: SourceType
    source_url: str | None
    created_at: datetime
    purpose: Purpose
    score: int
    score_label: str
    breakdown: list[ScoreLine]
    findings: list[Finding]
    field_rows: list[FieldRow]
    form_groups: list[FormGroup]
    notes: list[Finding]
    counts: ReportCounts
    necessity: list[FieldNecessity]
    rules_version: str
    duties_effective_from: date
    disclaimer: str
    fix_id: str | None
    monitor_enabled: bool
    sample: bool


class ReportSummary(BaseModel):
    id: str
    scan_id: str
    form_title: str
    source_type: SourceType
    score: int
    issues: int
    created_at: datetime
    sample: bool


# ---- fixes / notices ---------------------------------------------------------------------------


class FixBody(BaseModel):
    deletion_date: date | None = None
    field_purposes: dict[str, str] | None = None


class CorrectedFormOut(BaseModel):
    title: str
    changes: list[FieldChange]
    summary_en: str


class FixOut(BaseModel):
    id: str
    report_id: str
    scan_id: str
    form_title: str
    created_at: datetime
    corrected_form: CorrectedFormOut
    notice_en: NoticeDocument
    notice_hi: NoticeDocument
    notice_version_hash: str
    rule3_coverage: Rule3Coverage
    google_form_description: str
    html_snippet: str
    notice_id: str
    notice_published: bool
    public_url: str | None
    disclaimer: str


class PublishResult(BaseModel):
    notice_id: str
    public_url: str
    published_at: datetime
    version_hash: str


class NoticeSummary(BaseModel):
    id: str
    form_title: str
    version: int
    version_hash: str
    published_at: datetime | None
    public_url: str | None
    consents_given: int
    consents_withdrawn: int
    open_requests: int


# ---- rules / why / ask ----------------------------------------------------------------------------


class RulesIndex(BaseModel):
    version: str
    rules: list[Rule]


class WhyClause(BaseModel):
    ref: RuleRef
    clause: Clause | None


class WhyResponse(BaseModel):
    rule: Rule
    clauses: list[WhyClause]
    related: list[ClauseHit]
    verified: bool


class AskBody(BaseModel):
    question: str = Field(min_length=2, max_length=500)
