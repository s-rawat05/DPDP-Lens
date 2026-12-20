"""Text helpers shared by ingestion, verification tests and search.

Nothing here changes words: we only join PDF lines, collapse whitespace and map the PDF's
line-break hyphen marker to a normal hyphen.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_WS = re.compile(r"\s+")
# pdfium marks a hyphen printed at a line break with U+FFFE; U+00AD is a soft hyphen.
_HYPHEN_MARKERS = {"\ufffe": "-", "\u00ad": "-", "\u2010": "-", "\u2011": "-"}


def clean_chars(text: str) -> str:
    """Map PDF hyphen markers to '-' and drop zero-width / control characters."""
    out: list[str] = []
    for ch in text:
        if ch in _HYPHEN_MARKERS:
            out.append(_HYPHEN_MARKERS[ch])
        elif ch in "\u200b\u200c\u200d\ufeff":
            continue
        elif unicodedata.category(ch) == "Cc" and ch not in "\n\t":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def squash(text: str) -> str:
    """Collapse all whitespace runs to one space and strip."""
    return _WS.sub(" ", text).strip()


def join_lines(lines: Iterable[str]) -> str:
    """Join PDF lines into running text.

    A line ending in an ASCII hyphen is joined to the next line WITHOUT a space and the hyphen
    is kept ("sub-" + "section" -> "sub-section"). The official PDFs only break lines at real
    compound hyphens, so this never changes a word. Every other break becomes one space.
    """
    out = ""
    for raw in lines:
        line = squash(clean_chars(raw))
        if not line:
            continue
        if not out:
            out = line
        elif out.endswith("-") and not out.endswith(" -"):
            out += line
        else:
            out += " " + line
    return out


def normalise_for_match(text: str) -> str:
    """Canonical form for verbatim checks: NFKC, unified quotes/dashes, collapsed whitespace."""
    t = unicodedata.normalize("NFKC", clean_chars(text))
    t = t.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = t.replace("\u2013", "-").replace("\u2014", "-")
    return squash(t)


# letters/digits of any script, plus Devanagari vowel signs and virama (not \w in Python)
_TOKEN = re.compile(r"(?:[^\W_]|[\u0900-\u097F])+", re.UNICODE)


def word_tokens(text: str) -> list[str]:
    """Lower-cased word tokens (letters/digits, any script)."""
    return _TOKEN.findall(unicodedata.normalize("NFKC", text).lower())
