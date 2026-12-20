"""Small text helpers shared by the parsers (EN + HI keyword patterns, whitespace, URLs)."""

from __future__ import annotations

import re

from app.schemas.form import FormLink, InputType

# Consent wording on a checkbox / choice ("I agree", "consent", "सहमति" ...).
CONSENT_RE = re.compile(
    r"\bi\s+(?:hereby\s+)?(?:agree|consent|accept|authori[sz]e)\b|\bconsent\b|\bagree(?:d|ment)?\b"
    r"|\bterms\s+(?:and|&)\s+conditions\b|\bprivacy\s+(?:policy|notice)\b"
    r"|सहमति|सहमत|स्वीकार\s*कर|अनुमति\s*देत",
    re.IGNORECASE,
)
EMAIL_HINT_RE = re.compile(r"\be-?mail\b|ई-?मेल|ईमेल", re.IGNORECASE)
PHONE_HINT_RE = re.compile(
    r"\b(?:phone|mobile|cell|whats\s?app|contact\s+(?:no|number))\b|मोबाइल|फ़ोन|फोन|दूरभाष", re.IGNORECASE
)
DOB_HINT_RE = re.compile(r"\b(?:date\s+of\s+birth|d\.?o\.?b\.?|birth\s*date)\b|जन्म\s*तिथि|जन्मतिथि", re.IGNORECASE)
URL_RE = re.compile(r"https?://[^\s<>\"'\])}]+", re.IGNORECASE)
# Links that look like a privacy notice / contact / grievance page (link text or href).
PRIVACY_LINK_RE = re.compile(
    r"privacy|data[\s_-]*protection|grievance|contact|\bdpo\b|terms|"
    r"गोपनीयता|शिकायत|संपर्क|सम्पर्क|निजता",
    re.IGNORECASE,
)


def clean(text: str | None) -> str:
    """Collapse whitespace; keep single newlines between paragraphs."""
    if not text:
        return ""
    lines = [" ".join(line.split()) for line in str(text).replace("\r", "\n").split("\n")]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def one_line(text: str | None) -> str:
    return " ".join((text or "").split())


def looks_like_consent(*texts: str) -> bool:
    return any(CONSENT_RE.search(t or "") for t in texts)


def refine_text_type(label: str, base: InputType = InputType.short_text) -> InputType:
    """Upgrade a generic text box to email/phone/date when its label clearly says so."""
    if base not in (InputType.short_text, InputType.number):
        return base
    head = (label or "").strip().split("\n", 1)[0][:60]  # long notes that merely mention "email" don't count
    if EMAIL_HINT_RE.search(head):
        return InputType.email
    if PHONE_HINT_RE.search(head):
        return InputType.phone
    if DOB_HINT_RE.search(head):
        return InputType.date
    return base


def urls_in(text: str) -> list[str]:
    return [u.rstrip(".,;:!?") for u in URL_RE.findall(text or "")]


def dedupe_links(links: list[FormLink], limit: int = 50) -> list[FormLink]:
    seen: set[str] = set()
    out: list[FormLink] = []
    for link in links:
        key = link.href.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(FormLink(text=one_line(link.text)[:200], href=key[:2000]))
        if len(out) >= limit:
            break
    return out
