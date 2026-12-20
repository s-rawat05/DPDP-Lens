"""Index legal/clauses.json into the clauses table (pgvector) for Why? related clauses and Ask Lens.

Clause text comes only from legal/clauses.json (generated from the official PDFs by app.ask.ingest);
the embedding + upsert is app.ask.search.index_clauses. This module makes sure the table exists with
the embedder's dimension and drops rows embedded by a different model.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import Engine, text

from app.db.migrate import ensure_clauses_table
from app.db.session import get_engine

log = logging.getLogger(__name__)
_indexed_cache: dict[str, tuple[float, bool]] = {}


def index_clauses(engine: Engine | None = None) -> int:
    from sqlalchemy.orm import Session

    from app.services import external

    engine = engine or get_engine()
    emb = external.embedder()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        ensure_clauses_table(conn, int(emb.dim))
    with Session(engine) as session:
        session.execute(text("DELETE FROM clauses WHERE embed_model IS DISTINCT FROM :m"), {"m": emb.name})
        count = external.index_clauses(session)
        session.commit()
    _indexed_cache.clear()
    log.info("Indexed %s clauses with %s (dim %s)", count, emb.name, emb.dim)
    return count


def clauses_indexed(session: Any, ttl_s: float = 60.0) -> bool:
    """True when the clauses table holds rows embedded with the configured embedder (cached briefly)."""
    try:
        from app.services import external

        name = external.embedder().name
    except Exception:  # noqa: BLE001 - no embedder: use in-memory search
        return False
    cached = _indexed_cache.get(name)
    if cached and time.monotonic() - cached[0] < ttl_s:
        return cached[1]
    try:
        row = session.execute(text("SELECT 1 FROM clauses WHERE embed_model = :m LIMIT 1"), {"m": name}).first()
        ok = row is not None
    except Exception:  # noqa: BLE001 - table missing
        session.rollback()
        ok = False
    _indexed_cache[name] = (time.monotonic(), ok)
    return ok
