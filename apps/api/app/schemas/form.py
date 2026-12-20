"""NormalisedForm: the single shape every parser (Google Form, website, paper) produces.

We only ever store a form's *structure* (questions, field types, help text) - never responses.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    google_form = "google_form"
    website = "website"
    paper = "paper"


class InputType(StrEnum):
    short_text = "short_text"
    long_text = "long_text"
    email = "email"
    phone = "phone"
    number = "number"
    date = "date"
    choice = "choice"
    checkbox = "checkbox"
    dropdown = "dropdown"
    file_upload = "file_upload"
    scale = "scale"
    grid = "grid"
    other = "other"


class FormField(BaseModel):
    field_id: str
    position: int = 0
    label: str
    help_text: str = ""
    input_type: InputType = InputType.short_text
    required: bool = False
    options: list[str] = Field(default_factory=list)
    is_consent_control: bool = False
    prechecked: bool = False


class FormSection(BaseModel):
    title: str = ""
    text: str = ""


class FormLink(BaseModel):
    text: str = ""
    href: str = ""


class NormalisedForm(BaseModel):
    source_type: SourceType
    source_url: str | None = None
    title: str = ""
    description_text: str = ""
    sections: list[FormSection] = Field(default_factory=list)
    fields: list[FormField] = Field(default_factory=list)
    links: list[FormLink] = Field(default_factory=list)
    structure_hash: str = ""

    def all_text(self) -> str:
        """Every piece of visible text on the form (used for evidence checks and keyword detectors)."""
        parts: list[str] = [self.title, self.description_text]
        for s in self.sections:
            parts += [s.title, s.text]
        for f in self.fields:
            parts += [f.label, f.help_text, *f.options]
        for link in self.links:
            parts.append(link.text)
        return "\n".join(p for p in parts if p)

    def compute_structure_hash(self) -> str:
        """sha256 of the normalised structure. Changes when questions/options/text change."""
        payload = {
            "title": self.title.strip(),
            "description": " ".join(self.description_text.split()),
            "sections": [[s.title.strip(), " ".join(s.text.split())] for s in self.sections],
            "fields": [
                [
                    f.position,
                    " ".join(f.label.split()),
                    " ".join(f.help_text.split()),
                    f.input_type.value,
                    f.required,
                    [o.strip() for o in f.options],
                    f.is_consent_control,
                    f.prechecked,
                ]
                for f in sorted(self.fields, key=lambda x: x.position)
            ],
            "links": sorted([link.href for link in self.links]),
        }
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()

    def with_hash(self) -> NormalisedForm:
        self.structure_hash = self.compute_structure_hash()
        return self
