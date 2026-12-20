"""SQLAlchemy 2 ORM models. Mirrors app/db/migrations/*.sql (the SQL files are the source of truth).

We never store form responses: only a form's structure, its labels and the owner's review answers.
The `clauses` table is managed with raw SQL (its vector dimension depends on the embedder).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=new_id)


def _uuid_fk(target: str, *, nullable: bool = False, ondelete: str | None = None) -> Mapped[Any]:
    return mapped_column(PG_UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable)


def _ts(nullable: bool = False) -> Mapped[Any]:
    if nullable:
        return mapped_column(DateTime(timezone=True), nullable=True)
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Organisation(Base):
    __tablename__ = "organisations"
    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    org_type: Mapped[str] = mapped_column(Text, default="other")
    contact_name: Mapped[str] = mapped_column(Text, default="")
    contact_email: Mapped[str] = mapped_column(Text, default="")
    contact_phone: Mapped[str] = mapped_column(Text, default="")
    dpo_name: Mapped[str] = mapped_column(Text, default="")
    default_retention_days: Mapped[int] = mapped_column(Integer, default=90)
    request_response_days: Mapped[int] = mapped_column(Integer, default=90)
    purge_after_days: Mapped[int] = mapped_column(Integer, default=30)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    salt: Mapped[str] = mapped_column(Text)  # per-org secret for principal_ref hashing
    created_at: Mapped[datetime] = _ts()


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, default="owner")
    created_at: Mapped[datetime] = _ts()


class Form(Base):
    __tablename__ = "forms"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    source_type: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(Text, default="")
    structure_hash: Mapped[str] = mapped_column(Text, default="")
    monitor_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    last_scan_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    last_checked_at: Mapped[datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = _ts()


class Scan(Base):
    __tablename__ = "scans"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    form_id: Mapped[uuid.UUID | None] = _uuid_fk("forms.id", nullable=True, ondelete="SET NULL")
    parent_scan_id: Mapped[uuid.UUID | None] = _uuid_fk("scans.id", nullable=True, ondelete="CASCADE")
    source_type: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    org_type: Mapped[str] = mapped_column(Text, default="other")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    form: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    labels: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    signals: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    necessity_answers: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    context_answers: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    field_purposes: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    classifier: Mapped[str] = mapped_column(Text, default="")
    warnings: Mapped[list[str]] = mapped_column(JSONB, default=list)
    site: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = _ts()


class ScanEventRow(Base):
    __tablename__ = "scan_events"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    scan_id: Mapped[uuid.UUID] = _uuid_fk("scans.id", ondelete="CASCADE")
    step: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = _ts()


class ReportRow(Base):
    __tablename__ = "reports"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    scan_id: Mapped[uuid.UUID] = _uuid_fk("scans.id", ondelete="CASCADE")
    form_id: Mapped[uuid.UUID | None] = _uuid_fk("forms.id", nullable=True, ondelete="SET NULL")
    purpose: Mapped[str] = mapped_column(Text)
    report: Mapped[dict[str, Any]] = mapped_column(JSONB)
    score: Mapped[int] = mapped_column(Integer)
    rules_version: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = _ts()


class FixRow(Base):
    __tablename__ = "fixes"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    report_id: Mapped[uuid.UUID] = _uuid_fk("reports.id", ondelete="CASCADE")
    scan_id: Mapped[uuid.UUID] = _uuid_fk("scans.id", ondelete="CASCADE")
    form_id: Mapped[uuid.UUID | None] = _uuid_fk("forms.id", nullable=True, ondelete="SET NULL")
    notice_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True))
    bundle: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _ts()


class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    form_id: Mapped[uuid.UUID | None] = _uuid_fk("forms.id", nullable=True, ondelete="SET NULL")
    fix_id: Mapped[uuid.UUID | None] = _uuid_fk("fixes.id", nullable=True, ondelete="SET NULL")
    version: Mapped[int] = mapped_column(Integer)
    version_hash: Mapped[str] = mapped_column(Text)
    form_title: Mapped[str] = mapped_column(Text, default="")
    en_markdown: Mapped[str] = mapped_column(Text, default="")
    en_html: Mapped[str] = mapped_column(Text, default="")
    hi_markdown: Mapped[str] = mapped_column(Text, default="")
    hi_html: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts()


class ConsentRecordRow(Base):
    __tablename__ = "consent_records"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    notice_id: Mapped[uuid.UUID] = _uuid_fk("notices.id", ondelete="CASCADE")
    principal_ref: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)  # given | withdrawn
    notice_version_hash: Mapped[str] = mapped_column(Text)
    reference: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = _ts()


class RightsRequestRow(Base):
    __tablename__ = "rights_requests"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _uuid_fk("organisations.id", ondelete="CASCADE")
    notice_id: Mapped[uuid.UUID] = _uuid_fk("notices.id", ondelete="CASCADE")
    reference: Mapped[str] = mapped_column(Text, unique=True)
    type: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="open")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = _ts(nullable=True)
    purge_after: Mapped[datetime | None] = _ts(nullable=True)
    purged_at: Mapped[datetime | None] = _ts(nullable=True)
    requester_contact_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # Fernet token
    details: Mapped[str] = mapped_column(Text, default="")
    reminded_t7: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded_t1: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded_overdue: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = _ts()


class OutboxEmailRow(Base):
    __tablename__ = "outbox_emails"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID | None] = _uuid_fk("organisations.id", nullable=True, ondelete="CASCADE")
    request_id: Mapped[uuid.UUID | None] = _uuid_fk("rights_requests.id", nullable=True, ondelete="SET NULL")
    to_addr: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    via: Mapped[str] = mapped_column(Text)  # smtp | outbox | n8n
    created_at: Mapped[datetime] = _ts()


class LLMCacheRow(Base):
    __tablename__ = "llm_cache"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _ts()


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(Text)
    target_type: Mapped[str] = mapped_column(Text, default="")
    target_id: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = _ts()
