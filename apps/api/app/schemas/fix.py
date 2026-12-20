"""Schemas for the FIX step: corrected form spec, notice content and exports."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class FieldChangeKind(StrEnum):
    keep = "keep"
    remove = "remove"
    make_optional = "make_optional"
    replace = "replace"  # type: ignore[assignment]  # enum member named like str.replace
    add = "add"
    edit = "edit"  # e.g. untick a pre-ticked consent box, add help text stating the purpose


class FieldChange(BaseModel):
    kind: FieldChangeKind
    field_id: str | None = None  # None for added fields
    position: int = 0
    before_label: str | None = None
    after_label: str | None = None
    after_label_hi: str | None = None
    after_input_type: str | None = None
    after_required: bool | None = None
    after_options: list[str] = Field(default_factory=list)
    after_help_text: str | None = None
    prechecked: bool = False
    reason_en: str = ""
    rule_ids: list[str] = Field(default_factory=list)


class CorrectedForm(BaseModel):
    title: str
    changes: list[FieldChange]
    summary_en: str = ""


class NoticeSlots(BaseModel):
    """Slots of the human-written templates in rules/notice_templates/{en,hi}.md."""

    org_name: str
    form_title: str
    data_items: list[dict[str, str]]  # [{"label": ..., "purpose": ...}] itemised from the final fields
    purpose: str  # specified purpose
    enables: str  # goods/services/uses enabled by the processing
    notice_url: str  # hosted notice page
    withdraw_url: str
    request_url: str
    contact_name: str
    contact_email: str
    contact_phone: str = ""
    dpo_name: str = ""
    grievance_days: int = 90
    deletion_date: str  # human readable, e.g. "31 March 2027"
    language_note: str = ""
    board_complaint_text: str = ""
    children_block: bool = False


class NoticeDocument(BaseModel):
    lang: str  # "en" | "hi"
    markdown: str
    html: str  # sanitised HTML rendered from markdown (never LLM HTML)
    plain_text: str
    review_translation_slots: list[str] = Field(default_factory=list)  # slots filled by machine in Hindi
    missing_slots: list[str] = Field(default_factory=list)


class Rule3Coverage(BaseModel):
    """Checks the generated notice covers every Rule 3 item (used by tests + eval)."""

    itemised_personal_data: bool
    specified_purpose: bool
    goods_services_or_uses: bool
    communication_link: bool
    withdraw_consent: bool
    exercise_rights: bool
    complaint_to_board: bool
    missing: list[str] = Field(default_factory=list)


class FixBundle(BaseModel):
    corrected_form: CorrectedForm
    notice_en: NoticeDocument
    notice_hi: NoticeDocument
    notice_version_hash: str
    rule3_coverage: Rule3Coverage
    google_form_description: str  # copy-ready text
    html_snippet: str
    disclaimer: str = "DPDP Lens is a compliance aid, not legal advice."
