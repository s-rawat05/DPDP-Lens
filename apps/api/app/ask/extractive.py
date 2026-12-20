"""Extractive answers: the most relevant sentences quoted verbatim from retrieved clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ask.lexical import EXPANSIONS, LexicalIndex, terms
from app.schemas.legal import ClauseHit

MAX_SENTENCES = 3
MAX_QUOTE_CHARS = 420
MIN_UNIT_CHARS = 25
LEAD_IN_TARGET = 160  # a unit ending in a dash/colon is merged with what follows up to this length

# Split after ". ", "; ", ":—" etc. when the next unit starts a sentence or a list item.
_SPLIT = re.compile(r"(?<=[.;:—–])\s+(?=\(\w{1,4}\)\s|\d+\.\s|[A-Z“\"])")
_LEAD_MARKER = re.compile(r"^(?:\d+\.\s*)?(?:\(\w{1,4}\)\s*)?")
_LEAD_IN_END = re.compile(r"[—–:]\s*$")


@dataclass(frozen=True)
class Quote:
    hit_rank: int
    clause_id: str
    provision: str
    text: str  # verbatim substring of the clause text (possibly cut, see `cut`)
    cut: bool
    score: float


def sentences(text: str) -> list[str]:
    """Verbatim sentence-like units of a clause. A lead-in ending in a dash or colon ("shall
    intimate to the Board, —") is merged with the items after it; leading "(4) " / "6. (1) "
    markers are removed. Every unit is a substring of `text`."""
    raw = [r.strip() for r in _SPLIT.split(text) if r.strip()]
    merged: list[str] = []
    i = 0
    while i < len(raw):
        unit = raw[i]
        first = True
        while _LEAD_IN_END.search(unit) and i + 1 < len(raw) and (first or len(unit) < LEAD_IN_TARGET):
            i += 1
            unit = f"{unit} {raw[i]}"
            first = False
        merged.append(unit)
        i += 1
    units = []
    for unit in merged:
        unit = _LEAD_MARKER.sub("", unit, count=1).strip()
        if len(unit) >= MIN_UNIT_CHARS and not unit.startswith("[See") and unit in text:
            units.append(unit)
    return units


def _cut(unit: str) -> tuple[str, bool]:
    if len(unit) <= MAX_QUOTE_CHARS:
        return unit, False
    cut = unit[:MAX_QUOTE_CHARS].rsplit(" ", 1)[0].rstrip(",;:")
    return cut, True


def _unit_score(q_terms: list[str], unit: str, lex: LexicalIndex) -> float:
    have = set(terms(unit))
    q = list(dict.fromkeys(q_terms))
    total = sum(lex.weight(t) for t in q)
    if total <= 0:
        return 0.0
    found = sum(lex.weight(t) for t in q if t in have or any(x in have for x in EXPANSIONS.get(t, ())))
    return found / total


def pick_quotes(question: str, hits: list[ClauseHit], lex: LexicalIndex) -> list[Quote]:
    """1-3 best units across the retrieved clauses (top clause always contributes one)."""
    q_terms = terms(question)
    cands: list[tuple[float, int, int, Quote]] = []
    for rank, hit in enumerate(hits):
        prior = 0.25 * hit.score - 0.03 * rank
        for i, unit in enumerate(sentences(hit.clause.text)):
            fragment = 0.1 if unit[:1].islower() else 0.0  # a list item torn from its lead-in
            s = _unit_score(q_terms, unit, lex) + prior - 0.0005 * len(unit) / 10 - fragment
            text, cut = _cut(unit)
            cands.append((s, rank, i, Quote(rank, hit.clause.id, hit.clause.provision, text, cut, s)))
    if not cands:
        return []
    cands.sort(key=lambda c: (-round(c[0], 9), c[1], c[2]))
    best_top = next((c for c in cands if c[1] == 0), cands[0])
    chosen = [best_top]
    for c in cands:
        if len(chosen) >= MAX_SENTENCES:
            break
        per_clause = sum(1 for x in chosen if x[1] == c[1])
        if (c is best_top or c[0] < best_top[0] * 0.8 or per_clause >= (2 if c[1] == 0 else 1)
                or any(c[3].text == x[3].text for x in chosen)):
            continue
        chosen.append(c)
    chosen.sort(key=lambda c: (c[1], c[2]))
    return [c[3] for c in chosen]


def format_quotes(quotes: list[Quote]) -> str:
    lines = []
    for q in quotes:
        body = q.text + (" …" if q.cut else "")
        lines.append(f'{q.provision}: "{body}"')
    return "\n".join(lines)
