"""Minimal slot template engine for rules/notice_templates/{en,hi}.md.

Syntax (templates are trusted, written by the team):
  {{slot}}                    replaced by an already-escaped Markdown value
  {{#flag}} ... {{/flag}}     kept only when the flag is true (no nesting of the same flag)
  <!-- comment -->            removed before rendering
Substitution is a single pass, so a value that contains "{{...}}" is never expanded.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

LANGS = ("en", "hi")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_SECTION = re.compile(r"\{\{#([a-z_]+)\}\}(.*?)\{\{/\1\}\}", re.S)
_SLOT = re.compile(r"\{\{([a-z_]+)\}\}")

# Text the templates contain, used by rule3_coverage() and the exports to find content.
HEADINGS: dict[str, dict[str, str]] = {
    "en": {
        "collect": "What we collect",
        "why": "Why we collect it",
        "withdraw": "How to withdraw your consent",
        "rights": "Your rights and how to use them",
        "board": "Complaints to the Data Protection Board of India",
        "contact": "Who to contact",
        "delete": "When we delete your responses",
        "language": "Language",
        "children": "If you are under 18",
    },
    "hi": {
        "collect": "हम कौन-सी जानकारी लेते हैं",
        "why": "हम यह जानकारी क्यों लेते हैं",
        "withdraw": "अपनी सहमति कैसे वापस लें",
        "rights": "आपके अधिकार और उनका उपयोग कैसे करें",
        "board": "भारतीय डेटा संरक्षण बोर्ड में शिकायत",
        "contact": "किससे संपर्क करें",
        "delete": "हम आपके उत्तर कब हटाएँगे",
        "language": "भाषा",
        "children": "यदि आपकी आयु 18 वर्ष से कम है",
    },
}
MARKERS: dict[str, dict[str, str]] = {
    "en": {"purpose": "Purpose:", "enables": "What this lets us do:", "board": "Data Protection Board of India"},
    "hi": {"purpose": "उद्देश्य:", "enables": "इससे हम क्या कर पाते हैं:", "board": "भारतीय डेटा संरक्षण बोर्ड"},
}
MISSING: dict[str, str] = {"en": "[missing: {name}]", "hi": "[जोड़ना बाकी: {name}]"}
MISSING_NAMES: dict[str, dict[str, str]] = {
    "en": {
        "org_name": "organisation name", "form_title": "form title", "purpose": "purpose",
        "enables": "what the purpose enables", "notice_url": "notice link", "withdraw_url": "withdrawal link",
        "request_url": "request link", "contact_email": "contact email", "deletion_date": "deletion date",
        "data_items": "list of personal data",
    },
    "hi": {
        "org_name": "संस्था का नाम", "form_title": "फ़ॉर्म का नाम", "purpose": "उद्देश्य",
        "enables": "उद्देश्य से क्या संभव होता है", "notice_url": "सूचना का लिंक",
        "withdraw_url": "सहमति वापसी का लिंक", "request_url": "अनुरोध का लिंक",
        "contact_email": "संपर्क ईमेल", "deletion_date": "हटाने की तिथि", "data_items": "व्यक्तिगत डेटा की सूची",
    },
}
HINDI_MONTHS = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर",
                "नवंबर", "दिसंबर")


def template_path(lang: str) -> Path:
    if lang not in LANGS:
        raise ValueError(f"Unsupported notice language: {lang}")
    return Path(get_settings().rules_dir) / "notice_templates" / f"{lang}.md"


@lru_cache(maxsize=8)
def _load(path: Path, mtime: float) -> str:
    return _COMMENT.sub("", path.read_text(encoding="utf-8")).strip() + "\n"


def load_template(lang: str) -> str:
    path = template_path(lang)
    return _load(path, path.stat().st_mtime)


def template_slots(template: str) -> set[str]:
    return set(_SLOT.findall(template))


def fill(template: str, values: Mapping[str, str], flags: Mapping[str, bool]) -> str:
    """Fill sections and slots. Raises ValueError for a slot the caller did not provide."""

    def section(m: re.Match[str]) -> str:
        return m.group(2) if flags.get(m.group(1)) else ""

    previous = None
    text = template
    while previous != text:  # sections may contain other (different) sections
        previous, text = text, _SECTION.sub(section, text)

    def slot(m: re.Match[str]) -> str:
        name = m.group(1)
        if name not in values:
            raise ValueError(f"Template slot without a value: {name}")
        return values[name]

    text = _SLOT.sub(slot, text)
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
