"""Apply app/db/migrations/*.sql in order, recording each in schema_migrations.

Statements run one at a time in autocommit mode so the same files work on YugabyteDB (where
DDL is not transactional) and PostgreSQL. Placeholders:
  {{NONCONCURRENTLY}}  -> "NONCONCURRENTLY" on YugabyteDB, "" on PostgreSQL
The clauses table is created here in Python because its vector dimension comes from the
configured embedder; when the dimension changes the table is dropped, recreated and re-indexed.
"""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from sqlalchemy import Connection, Engine, text

from app.core.config import get_settings
from app.db.session import get_engine, is_yugabyte

log = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_TRANSIENT = ("catalog version mismatch", "schema version mismatch", "restart read required",
              "could not serialize", "try again", "conflicts with higher priority transaction")


def split_statements(sql: str) -> list[str]:
    """Split a migration file into statements (no semicolons inside strings, by convention)."""
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    parts = re.split(r";\s*(?:\n|$)", "\n".join(lines))
    return [p.strip() for p in parts if p.strip()]


def render(stmt: str, *, yugabyte: bool) -> str:
    return stmt.replace("{{NONCONCURRENTLY}}", "NONCONCURRENTLY" if yugabyte else "")


def _exec(conn: Connection, stmt: str, attempts: int = 6) -> None:
    for i in range(attempts):
        try:
            conn.exec_driver_sql(stmt)
            return
        except Exception as exc:  # noqa: BLE001 - retried only for YugabyteDB transient DDL errors
            msg = str(exc).lower()
            if i + 1 < attempts and any(t in msg for t in _TRANSIENT):
                time.sleep(0.5 * (i + 1))
                continue
            raise


def migration_files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def apply_migrations(engine: Engine | None = None, *, with_clauses: bool = True) -> list[str]:
    """Apply pending migrations. Returns the versions applied in this call."""
    engine = engine or get_engine()
    applied_now: list[str] = []
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        yb = is_yugabyte(conn)
        _exec(conn, "CREATE TABLE IF NOT EXISTS schema_migrations ("
                    "version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        done = {r[0] for r in conn.execute(text("SELECT version FROM schema_migrations"))}
        for path in migration_files():
            version = path.stem
            if version in done:
                continue
            log.info("Applying migration %s", version)
            for stmt in split_statements(path.read_text(encoding="utf-8")):
                _exec(conn, render(stmt, yugabyte=yb))
            conn.execute(text("INSERT INTO schema_migrations (version) VALUES (:v) ON CONFLICT DO NOTHING"),
                         {"v": version})
            applied_now.append(version)
        if with_clauses:
            recreated = ensure_clauses_table(conn, embedder_dim(), yugabyte=yb)
            if recreated:
                _reindex_best_effort()
    return applied_now


# ---- clauses (pgvector) ---------------------------------------------------------------------


def embedder_dim() -> int:
    """Vector dimension of the configured embedder (hash embedder dim if the module is missing)."""
    try:
        from app.llm.embeddings import get_embedder

        return int(get_embedder(get_settings()).dim)
    except ImportError:
        return int(get_settings().hash_embed_dim)


def current_clauses_dim(conn: Connection) -> int | None:
    row = conn.execute(text(
        "SELECT format_type(a.atttypid, a.atttypmod) FROM pg_attribute a "
        "JOIN pg_class c ON c.oid = a.attrelid "
        "WHERE c.oid = to_regclass('clauses') AND a.attname = 'embedding' AND NOT a.attisdropped"
    )).first()
    if row is None or row[0] is None:
        return None
    m = re.search(r"\((\d+)\)", str(row[0]))
    return int(m.group(1)) if m else None


def clauses_table_exists(conn: Connection) -> bool:
    return conn.execute(text("SELECT to_regclass('clauses') IS NOT NULL")).scalar() is True


def ensure_clauses_table(conn: Connection, dim: int, *, yugabyte: bool | None = None) -> bool:
    """Create the clauses table + vector index. Returns True when an existing table was recreated
    because its embedding dimension differed (the caller should re-index)."""
    if yugabyte is None:
        yugabyte = is_yugabyte(conn)
    existed = clauses_table_exists(conn)
    recreated = False
    if existed and current_clauses_dim(conn) != dim:
        log.warning("Embedding dimension changed (now %s): recreating the clauses table", dim)
        _exec(conn, "DROP TABLE IF EXISTS clauses")
        recreated = True
    _exec(conn, (
        "CREATE TABLE IF NOT EXISTS clauses ("
        "id TEXT PRIMARY KEY, instrument TEXT, provision TEXT, parent TEXT NULL, heading TEXT, "
        "text TEXT, source_url TEXT, source_file TEXT, page INT, amended_by JSONB, "
        f"amendment_note TEXT, embed_model TEXT, embedding vector({int(dim)}))"
    ))
    if yugabyte:
        idx = ("CREATE INDEX NONCONCURRENTLY IF NOT EXISTS clauses_embedding_idx "
               "ON clauses USING ybhnsw (embedding vector_cosine_ops)")
    else:
        idx = ("CREATE INDEX IF NOT EXISTS clauses_embedding_idx "
               "ON clauses USING hnsw (embedding vector_cosine_ops)")
    _exec(conn, idx)
    return recreated


def _reindex_best_effort() -> None:
    try:
        from app.services.clauses_index import index_clauses

        count = index_clauses()
        log.info("Re-indexed %s clauses after the embedding dimension changed", count)
    except Exception as exc:  # noqa: BLE001 - migrations must not fail because ingest is missing
        log.warning("Could not re-index clauses automatically (%s). Run: python -m app.cli index-clauses",
                    type(exc).__name__)
