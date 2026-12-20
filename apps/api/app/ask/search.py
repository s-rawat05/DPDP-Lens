"""Semantic clause search: pgvector (<=>) with a DB session, in-memory cosine otherwise.

Ranking is hybrid and deterministic (app.ask.ranking): cosine similarity blended with BM25 and
query-word coverage; ties break by the clause's order in legal/clauses.json.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import text as sql

from app.ask.clauses import clause_index, default_clauses_path, family_ids
from app.ask.ranking import score_candidates
from app.llm.embeddings import Embedder, get_embedder
from app.schemas.legal import Clause, ClauseHit

log = logging.getLogger(__name__)

MIN_POOL = 60  # candidates fetched from pgvector before lexical re-ranking

SEARCH_SQL = (
    "SELECT id, 1 - (embedding <=> CAST(:q AS vector)) AS score FROM clauses "
    "WHERE embed_model = :m ORDER BY embedding <=> CAST(:q AS vector) LIMIT :k"
)
UPSERT_SQL = """
INSERT INTO clauses (id, instrument, provision, parent, heading, text, source_url, source_file, page,
                     amended_by, amendment_note, embed_model, embedding)
VALUES (:id, :instrument, :provision, :parent, :heading, :text, :source_url, :source_file, :page,
        CAST(:amended_by AS JSONB), :amendment_note, :embed_model, CAST(:embedding AS vector))
ON CONFLICT (id) DO UPDATE SET
  instrument = EXCLUDED.instrument, provision = EXCLUDED.provision, parent = EXCLUDED.parent,
  heading = EXCLUDED.heading, text = EXCLUDED.text, source_url = EXCLUDED.source_url,
  source_file = EXCLUDED.source_file, page = EXCLUDED.page, amended_by = EXCLUDED.amended_by,
  amendment_note = EXCLUDED.amendment_note, embed_model = EXCLUDED.embed_model, embedding = EXCLUDED.embedding
"""


def clause_document(c: Clause) -> str:
    """The text we embed and match for a clause."""
    return f"{c.provision}. {c.heading} {c.text}"


def vector_literal(vec: Sequence[float]) -> str:
    return "[" + ",".join(f"{float(x):.7g}" for x in vec) + "]"


_MATRICES: dict[tuple[str, str], np.ndarray] = {}


def _matrix(pkey: str, embedder: Embedder) -> np.ndarray:
    key = (pkey, embedder.name)
    if key not in _MATRICES:
        docs = [clause_document(c) for c in clause_index(Path(pkey)).clauses]
        m = np.asarray(embedder.embed(docs), dtype=np.float64)
        norms = np.linalg.norm(m, axis=1, keepdims=True)
        _MATRICES[key] = m / np.where(norms == 0, 1.0, norms)
    return _MATRICES[key]


def path_key(path: Path | None = None) -> str:
    """Cache key for a clauses.json path (the default file when None)."""
    return str((path or default_clauses_path()).resolve())


def _query_vector(query: str, embedder: Embedder) -> np.ndarray:
    q = np.asarray(embedder.embed([query])[0], dtype=np.float64)
    n = np.linalg.norm(q)
    return q / n if n > 0 else q


def _rank(pkey: str, query: str, dense: dict[int, float], k: int, exclude: set[str]) -> list[ClauseHit]:
    clauses = clause_index(Path(pkey)).clauses
    dense = {pos: cos for pos, cos in dense.items() if clauses[pos].id not in exclude}
    return [ClauseHit(clause=clauses[s.pos].model_copy(), score=round(s.score, 6))
            for s in score_candidates(pkey, query, dense)[:k]]


def search_clauses(query: str, *, k: int = 3, session: Any = None, embedder: Embedder | None = None,
                   exclude_ids: Iterable[str] = (), path: Path | None = None) -> list[ClauseHit]:
    """Top-k clauses for `query`. Uses the `clauses` table via pgvector when a session is given
    (falling back to memory if that table holds no rows for this embedder)."""
    query = (query or "").strip()
    if not query or k <= 0:
        return []
    emb = embedder or get_embedder()
    exclude = set(exclude_ids)
    pk = path_key(path)
    qv = _query_vector(query, emb)
    if session is not None:
        positions = {c.id: i for i, c in enumerate(clause_index(Path(pk)).clauses)}
        pool = max(MIN_POOL, k * 5) + len(exclude)
        rows = session.execute(sql(SEARCH_SQL), {"q": vector_literal(qv.tolist()), "m": emb.name, "k": pool}).all()
        dense = {positions[r[0]]: float(r[1]) for r in rows if r[0] in positions}
        if dense:
            return _rank(pk, query, dense, k, exclude)
        log.warning("clauses table has no rows for embedder %s; searching in memory", emb.name)
    sims = _matrix(pk, emb) @ qv
    return _rank(pk, query, dict(enumerate(sims.tolist())), k, exclude)


def related_clauses(rule_refs_clause_ids: Iterable[str], text: str, k: int = 3, *, session: Any = None,
                    embedder: Embedder | None = None, path: Path | None = None) -> list[ClauseHit]:
    """Nearest clauses to `text`, excluding the rule's own clauses and their parents/children."""
    exclude: set[str] = set()
    for cid in rule_refs_clause_ids:
        exclude |= family_ids(cid, path)
    return search_clauses(text, k=k, session=session, embedder=embedder, exclude_ids=exclude, path=path)


DIM_SQL = ("SELECT atttypmod FROM pg_attribute WHERE attrelid = to_regclass('clauses') "
           "AND attname = 'embedding' AND NOT attisdropped")


def check_vector_dim(session: Any, embedder: Embedder) -> None:
    """Fail early, in plain words, when clauses.embedding was created with another dimension."""
    declared = session.execute(sql(DIM_SQL)).scalar()
    if declared is not None and int(declared) > 0 and int(declared) != embedder.dim:
        raise ValueError(f"The clauses.embedding column holds {declared}-dimension vectors but the embedder "
                         f"'{embedder.name}' produces {embedder.dim}. Re-create the table or change the embedder.")


def index_clauses(session: Any, embedder: Embedder | None = None, *, path: Path | None = None,
                  batch_size: int = 64) -> int:
    """Upsert every clause with its embedding into the `clauses` table. The caller commits."""
    emb = embedder or get_embedder()
    check_vector_dim(session, emb)
    clauses = clause_index(Path(path_key(path))).clauses
    done = 0
    for i in range(0, len(clauses), batch_size):
        batch = clauses[i:i + batch_size]
        vectors = emb.embed([clause_document(c) for c in batch])
        params = [{
            **c.model_dump(exclude={"amended_by"}),
            "amended_by": json.dumps(c.amended_by), "embed_model": emb.name, "embedding": vector_literal(v),
        } for c, v in zip(batch, vectors, strict=True)]
        session.execute(sql(UPSERT_SQL), params)
        done += len(batch)
    log.info("indexed %d clauses with %s", done, emb.name)
    return done
