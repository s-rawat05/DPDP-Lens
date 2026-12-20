"""Legal clause store schemas. Clause text is ONLY ever extracted from the official PDFs in /legal."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Clause(BaseModel):
    id: str  # stable id, e.g. "act:section-6(1)" / "rules:rule-3" / "rules:schedule-4"
    instrument: str  # "DPDP Act 2023" | "DPDP Rules 2025" | "DPDP (Removal of Difficulties) Order 2026"
    provision: str  # "Section 6(1)" | "Section 6" | "Rule 14(3)" | "Fourth Schedule"
    parent: str | None = None  # parent clause id, e.g. "act:section-6" for "act:section-6(1)"
    heading: str = ""  # marginal heading, e.g. "Consent."
    text: str  # verbatim text extracted from the official PDF (whitespace normalised)
    source_url: str
    source_file: str  # e.g. "legal/dpdp_act_2023.pdf"
    page: int  # 1-based page number in the source PDF
    amended_by: list[str] = Field(default_factory=list)  # e.g. ["S.O. 5458(E) dated 5 Oct 2026"]
    amendment_note: str = ""


class ClauseHit(BaseModel):
    clause: Clause
    score: float


class AskCitation(BaseModel):
    instrument: str
    provision: str
    heading: str = ""
    page: int | None = None
    source_url: str = ""


class AskAnswer(BaseModel):
    answer: str
    citations: list[AskCitation]
    grounded: bool  # False when nothing relevant was retrieved
    mode: str = "extractive"  # "llm" | "extractive"
    disclaimer: str = "DPDP Lens is a compliance aid, not legal advice."
