"""OCR line clean-up for paper forms: keep printed labels, DISCARD filled-in values.

Transparent heuristics (OCR engines cannot reliably tell handwriting from print):
* text after a label's colon (same line, or the next chunk after a wide gap) is a VALUE;
* fill-in marks (____, ...., / /) and format hints (DD/MM/YYYY) are blanks, not values;
* checkbox rows are options (a ticked box counts as a filled-in value; the tick is never kept);
* a short, low-confidence line right after a label is probable handwriting (a value).
Values are dropped here and never returned or logged; only the fact that one was seen is kept.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

BOX_RE = re.compile(r"\[\s*[xX✓✔vV]?\s*\]|\(\s*\)|[☐☑☒□■○◯❏❑]")
TICKED_RE = re.compile(r"\[\s*[xX✓✔]\s*\]|[☑☒■]")
_FILL_CHARS = re.compile(r"[_.\-–—/=|:\s\[\]()…·]+")
_FORMAT_HINT = re.compile(r"^(?:dd|mm|yy|yyyy|hh|d|m|y)(?:[\s/.\-]*(?:dd|mm|yy|yyyy|hh|d|m|y))*$", re.I)
_NOTE_WORDS = {"note", "nb", "n.b", "declaration", "important", "instructions", "instruction", "notice",
               "disclaimer", "undertaking", "नोट", "टिप्पणी", "घोषणा", "सूचना", "निर्देश"}
_SENTENCE_END = (".", "।", "!", "?")
LOW_CONF = 55.0


@dataclass
class Word:
    text: str
    conf: float  # 0-100
    box: tuple[float, float, float, float]  # x0, y0, x1, y1 in pixels


@dataclass
class CleanLine:
    text: str
    conf: float
    box: tuple[float, float, float, float]
    value_seen: bool
    value_low_conf: bool
    ends_with_label: bool


def is_blank(text: str) -> bool:
    rest = _FILL_CHARS.sub(" ", text).strip()
    return not rest or bool(_FORMAT_HINT.match(rest.replace(" ", "/")))


def is_sentence(words: list[str]) -> bool:
    return (len(words) >= 5 and words[-1].endswith(_SENTENCE_END)) or len(words) >= 9


def _is_label_word(w: str) -> bool:
    return w.endswith((":", "：")) and len(w.strip(":： ")) > 0 or w in (":", "：")


def _chunks(words: list[Word]) -> list[list[Word]]:
    if not words:
        return []
    height = statistics.median([w.box[3] - w.box[1] for w in words]) or 10.0
    out: list[list[Word]] = [[words[0]]]
    for prev, cur in zip(words, words[1:], strict=False):
        if cur.box[0] - prev.box[2] > max(1.5 * height, 25.0):
            out.append([cur])
        else:
            out[-1].append(cur)
    return out


def normalise_boxes(text: str) -> str:
    """Unify checkbox glyphs to "[ ]" (ticks are never kept) and fix "[ ] | agree" -> "[ ] I agree"."""
    text = re.sub(r"\[\s*[xX✓✔vV]?\s*\]|\(\s*\)|[☐☑☒□■○◯❏❑]", "[ ] ", text)
    text = re.sub(r"\[\s*\]\s*[|l1]\s+(?=[a-z])", "[ ] I ", text)
    return " ".join(text.split())


def clean_line(words: list[Word], *, after_label: bool) -> CleanLine | None:
    """Return the printed part of one OCR line, or None when the whole line is a filled-in value."""
    words = [w for w in words if w.text.strip()]
    if not words:
        return None
    joined = " ".join(w.text for w in words)
    mean_conf = statistics.fmean(w.conf for w in words)
    box = (min(w.box[0] for w in words), min(w.box[1] for w in words),
           max(w.box[2] for w in words), max(w.box[3] for w in words))
    if (after_label and mean_conf < LOW_CONF and len(words) <= 6 and not BOX_RE.search(joined)
            and not any(_is_label_word(w.text) for w in words) and not is_blank(joined)):
        return CleanLine("", mean_conf, box, True, True, False)  # probable handwriting under a label
    kept: list[Word] = []
    seen = low = False
    pending = False
    for chunk in _chunks(words):
        texts = [w.text for w in chunk]
        cut = max((i for i, t in enumerate(texts) if _is_label_word(t)), default=-1)
        head, tail = chunk[: cut + 1], chunk[cut + 1:]
        tail_text = " ".join(w.text for w in tail)
        note = bool(head) and head[0].text.strip(":：").lower() in _NOTE_WORDS
        if head:
            kept += head
            pending = not tail
        if not tail:
            continue
        if BOX_RE.search(tail_text):
            kept += tail
            seen = seen or bool(TICKED_RE.search(tail_text))
            pending = False
        elif is_blank(tail_text):
            pass
        elif note or is_sentence([w.text for w in tail]) or (not head and not pending):
            kept += tail
            pending = False
        else:  # text after "Label:" (or after a wide gap following one): a filled-in value
            seen = True
            low = low or statistics.fmean(w.conf for w in tail) < LOW_CONF
            pending = False
    text = normalise_boxes(" ".join(w.text for w in kept))
    text = re.sub(r"(?:\s*[_.…]{2,})+", "", text).strip()  # leftover fill-in marks
    if not text and not seen:
        return None
    if kept:  # the box covers only what we keep, not where the discarded answer was written
        box = (min(w.box[0] for w in kept), min(w.box[1] for w in kept),
               max(w.box[2] for w in kept), max(w.box[3] for w in kept))
    return CleanLine(text, mean_conf, box, seen, low, ends_with_label=bool(kept) and _is_label_word(kept[-1].text))
