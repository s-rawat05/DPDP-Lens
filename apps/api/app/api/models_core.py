"""Pydantic response/request models mirroring apps/web/src/api/types.ts (auth, org, system,
dashboard, ledger, public pages, monitors). snake_case on the wire; datetimes as ISO-8601."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.check import OrgType
from app.schemas.form import SourceType

RequestType = Literal["access", "correction", "erasure", "grievance", "nomination"]
RequestStatus = Literal["open", "in_progress", "closed", "rejected"]
ScanStatus = Literal["queued", "scanning", "classifying", "awaiting_review", "checking", "checked",
                     "fixed", "crawled", "error"]


class UserOut(BaseModel):
    id: str
    email: str
    role: Literal["owner", "member"]


class OrgOut(BaseModel):
    id: str
    name: str
    slug: str
    org_type: OrgType
    contact_name: str
    contact_email: str
    contact_phone: str
    dpo_name: str
    default_retention_days: int
    request_response_days: int
    purge_after_days: int
    is_sample: bool


class MeOut(BaseModel):
    user: UserOut
    org: OrgOut


class SignupBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    org_name: str = Field(min_length=2, max_length=120)
    org_type: OrgType = OrgType.other


class LoginBody(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=200)


class OrgPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    org_type: OrgType | None = None
    contact_name: str | None = Field(None, max_length=120)
    contact_email: EmailStr | Literal[""] | None = None
    contact_phone: str | None = Field(None, max_length=40)
    dpo_name: str | None = Field(None, max_length=120)
    default_retention_days: int | None = Field(None, ge=1, le=3650)
    request_response_days: int | None = Field(None, ge=1, le=365)
    purge_after_days: int | None = Field(None, ge=1, le=3650)


class OkOut(BaseModel):
    ok: bool = True


class HealthOut(BaseModel):
    status: str
    db: bool
    redis: bool | None
    warming_up: bool = False  # single-container demo: clauses/sample org still being prepared


class SystemInfo(BaseModel):
    version: str
    llm_provider: Literal["none", "anthropic", "openai_compat", "ollama"]
    llm_model: str | None
    embed_provider: str
    offline_mode: bool
    ocr_engine: str
    email_mode: Literal["smtp", "outbox"]
    n8n_enabled: bool
    demo_mode: bool
    duties_effective_date: date


class LastScan(BaseModel):
    scan_id: str
    report_id: str | None
    form_title: str
    source_type: SourceType
    status: ScanStatus
    score: int | None
    at: datetime


class DashboardOut(BaseModel):
    last_scan: LastScan | None
    requests_due_this_week: int
    open_requests: int
    overdue_requests: int
    consents_given: int
    consents_withdrawn: int
    reports_count: int
    monitored_forms: int
    duties_effective_date: date
    days_until_duties: int


# ---- ledger ---------------------------------------------------------------------------------


class ConsentRecordOut(BaseModel):
    id: str
    notice_id: str
    form_title: str
    principal_ref: str
    action: Literal["given", "withdrawn"]
    notice_version_hash: str
    at: datetime


class RightsRequestOut(BaseModel):
    id: str
    reference: str
    notice_id: str
    form_title: str
    type: RequestType
    status: RequestStatus
    received_at: datetime
    due_at: datetime
    closed_at: datetime | None
    purge_after: datetime | None
    days_left: int
    deadline_state: Literal["ok", "soon", "overdue", "closed"]
    requester_contact_masked: str
    details: str


class PatchRequestBody(BaseModel):
    status: RequestStatus


class OutboxEmailOut(BaseModel):
    id: str
    to: str
    subject: str
    body: str
    created_at: datetime
    via: Literal["smtp", "outbox", "n8n"]


class SentOut(BaseModel):
    sent: int


class PurgedOut(BaseModel):
    purged: int


class MonitorToggleBody(BaseModel):
    enabled: bool


class MonitorToggleOut(BaseModel):
    form_id: str
    enabled: bool


class MonitorChange(BaseModel):
    form_id: str
    title: str
    new_score: int | None
    scan_id: str


class MonitorRunResult(BaseModel):
    checked: int
    changed: list[MonitorChange]


# ---- public notice pages ----------------------------------------------------------------------


class NoticeText(BaseModel):
    html: str
    markdown: str


class PublicContact(BaseModel):
    name: str
    email: str
    phone: str
    dpo_name: str


class PublicNotice(BaseModel):
    org_name: str
    org_slug: str
    notice_id: str
    form_title: str
    notice_en: NoticeText
    notice_hi: NoticeText
    version_hash: str
    published_at: datetime
    request_types: list[RequestType]
    contact: PublicContact
    response_days: int
    disclaimer: str


class PublicEmailBody(BaseModel):
    email: EmailStr


class PublicRequestBody(BaseModel):
    type: RequestType
    contact: str = Field(min_length=3, max_length=200)
    details: str = Field("", max_length=2000)


class PublicActionResult(BaseModel):
    reference: str
    message: str
    due_at: datetime | None = None
