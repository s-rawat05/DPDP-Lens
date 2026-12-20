"""Hybrid, deterministic re-ranking of clause candidates (dense cosine + lexical signals)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.ask.clauses import clause_index
from app.ask.lexical import LexicalIndex, terms
from app.schemas.legal import Clause

W_DENSE = 0.35
W_BM25 = 0.40
W_COVERAGE = 0.25
DEFINITION_BOOST = 0.25
DEFINITION_PENALTY = 0.06  # definitions explain words; they rarely answer "how/when/must" questions

_DEF_INTENT = re.compile(r"^\s*(what|who)\s+(is|are)\b|\bdefin|\bmeaning\b|\bmean by\b|\bmeans\b", re.I)
_DEF_TERM = re.compile(r"^\([a-z]+\)\s*“([^”]+)”")


def lexical_document(c: Clause) -> str:
    """Heading counted twice (a match in the marginal heading is a strong signal); Illustrations
    are left out because their example wording is weak evidence of what a provision is about."""
    body = re.split(r"\bIllustrations?\.\s", c.text, maxsplit=1)[0]
    return f"{c.provision}. {c.heading} {c.heading} {body}"


@dataclass(frozen=True)
class RankIndex:
    lex: LexicalIndex
    definitions: tuple[tuple[str, int], ...]  # (defined term lower-case, clause position), longest first
    definition_positions: frozenset[int]


@lru_cache(maxsize=4)
def rank_index(path_key: str) -> RankIndex:
    clauses = clause_index(Path(path_key)).clauses
    defs = []
    for pos, c in enumerate(clauses):
        if re.match(r"^act:section-2\([a-z]+\)$", c.id) and (m := _DEF_TERM.match(c.text)):
            defs.append((m.group(1).lower(), pos))
    defs.sort(key=lambda d: (-len(d[0]), d[1]))
    return RankIndex(LexicalIndex.build([lexical_document(c) for c in clauses]), tuple(defs),
                     frozenset(pos for _, pos in defs))


def _definition_target(query: str, ri: RankIndex) -> int | None:
    if not _DEF_INTENT.search(query):
        return None
    q = " " + re.sub(r"[^\w\s-]", " ", query.lower()) + " "
    for term, pos in ri.definitions:
        if f" {term} " in q or f" {term}s " in q:
            return pos
    return None


@dataclass(frozen=True)
class Scored:
    pos: int
    score: float
    coverage: float


def score_candidates(path_key: str, query: str, dense: dict[int, float]) -> list[Scored]:
    """Blend the candidates' cosine scores with BM25 and coverage; best first, ties by position."""
    ri = rank_index(path_key)
    q_terms = terms(query)
    target = _definition_target(query, ri)
    definitional = bool(_DEF_INTENT.search(query))
    out = []
    for pos, cos in dense.items():
        cov = ri.lex.coverage(q_terms, pos)
        score = W_DENSE * max(cos, 0.0) + W_BM25 * ri.lex.bm25(q_terms, pos) + W_COVERAGE * cov
        if pos == target:
            score += DEFINITION_BOOST
        elif pos in ri.definition_positions and not definitional:
            score -= DEFINITION_PENALTY
        out.append(Scored(pos, min(score, 1.0), cov))
    out.sort(key=lambda s: (-round(s.score, 9), s.pos))
    return out


def query_coverage(path_key: str, query: str, clause_id: str) -> float:
    """Share of the query's (IDF-weighted) content words that the clause contains."""
    idx = clause_index(Path(path_key))
    pos = next((i for i, c in enumerate(idx.clauses) if c.id == clause_id), None)
    return 0.0 if pos is None else rank_index(path_key).lex.coverage(terms(query), pos)
