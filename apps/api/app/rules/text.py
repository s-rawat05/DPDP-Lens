"""Small text helpers shared by the rule-engine fact detectors (EN + HI)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

_WS = re.compile(r"\s+")
_LABEL_NOISE = re.compile(r"[*:?()\[\]{}\"“”'’.,;!|/\\_-]+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।])\s+|\n+")
MAX_TERM_CHARS = 120  # longer "terms" (e.g. a pasted paragraph as a label) are never matched


def norm(text: str) -> str:
    """Lower-case and collapse whitespace."""
    return _WS.sub(" ", text or "").strip().lower()


def clean_label(label: str) -> str:
    """'Phone number *' -> 'phone number' (punctuation removed, normalised)."""
    return norm(_LABEL_NOISE.sub(" ", label or ""))


def _is_ascii(s: str) -> bool:
    return all(ord(c) < 128 for c in s)


@lru_cache(maxsize=4096)
def _pattern(term: str) -> re.Pattern[str]:
    escaped = re.escape(term)
    if _is_ascii(term):
        # Word boundaries for English terms ("age" must not match "page").
        return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])")
    # Devanagari vowel signs are not word characters for `\b`, so plain substring for Hindi.
    return re.compile(escaped)


def contains_term(text: str, term: str) -> bool:
    """True if the normalised `term` occurs in the normalised `text` (EN: whole words)."""
    t = norm(term)
    return 0 < len(t) <= MAX_TERM_CHARS and bool(_pattern(t).search(norm(text)))


def contains_any(text: str, terms: Iterable[str]) -> bool:
    nt = norm(text)
    for term in terms:
        t = norm(term)
        if 0 < len(t) <= MAX_TERM_CHARS and _pattern(t).search(nt):
            return True
    return False


def sentences(text: str) -> list[str]:
    """Split text into rough sentences (EN full stop/?/! and the Hindi danda)."""
    return [s for s in (p.strip() for p in _SENTENCE_SPLIT.split(text or "")) if s]
