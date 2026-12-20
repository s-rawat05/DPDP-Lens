"""Evidence checks: an AI claim counts only if its quote appears verbatim in the form."""

from __future__ import annotations

import unicodedata

from app.schemas.form import NormalisedForm

MIN_QUOTE_CHARS = 4


def normalise_text(text: str) -> str:
    """NFC, case-folded, punctuation/symbols -> spaces, invisible format chars removed, spaces collapsed.

    Devanagari vowel signs and other combining marks are kept, so Hindi words stay intact.
    """
    text = unicodedata.normalize("NFC", text).casefold()
    out: list[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat == "Cf":  # zero-width joiner / non-joiner, soft hyphen, BOM
            continue
        out.append(" " if cat[0] in ("P", "S", "Z", "C") or ch.isspace() else ch)
    return " ".join("".join(out).split())


def quote_in_form(quote: str | None, form: NormalisedForm) -> bool:
    """True only if `quote` occurs verbatim in `form.all_text()`.

    Comparison ignores case, whitespace and punctuation and uses Unicode NFC. The quote must be at
    least 4 characters after normalisation and must line up with whole words (so "rivacy" does not
    match "privacy").
    """
    if not quote:
        return False
    needle = normalise_text(quote)
    if len(needle) < MIN_QUOTE_CHARS:
        return False
    haystack = normalise_text(form.all_text())
    return f" {needle} " in f" {haystack} "
