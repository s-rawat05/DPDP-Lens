"""Clause search: in-memory hybrid ranking, and pgvector on YugabyteDB / PostgreSQL.

DB tests read TEST_DATABASE_URL (one URL, or several separated by commas, e.g. the YugabyteDB and
the PostgreSQL test databases) and skip when it is unset. Each test run creates a throwaway schema
in that database, builds the clauses table + vector index there, and drops the schema afterwards.
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.ask.search import SEARCH_SQL, index_clauses, related_clauses, search_clauses, vector_literal
from app.llm.embeddings import HashEmbedder

EMB = HashEmbedder(384)


def _top(query: str, k: int = 3, **kw) -> list[str]:
    return [h.clause.provision for h in search_clauses(query, k=k, embedder=EMB, **kw)]


@pytest.mark.parametrize(("query", "expected", "k"), [
    ("withdraw consent", "Section 6(4)", 3),
    ("How can a user withdraw consent?", "Section 6(4)", 3),
    ("Who is a child under the Act?", "Section 2(f)", 1),
    ("verifiable consent of parent before processing data of a child", "Section 9(1)", 3),
    ("How many days do we have to respond to a grievance?", "Rule 14(3)", 1),
    ("What security safeguards are required?", "Rule 6", 3),
    ("Can schools track students for safety?", "Fourth Schedule Part A item 3", 3),
    ("What is a consent manager?", "Section 2(g)", 1),
    ("Does the Act apply to paper forms?", "Section 3", 1),
])
def test_in_memory_search_finds_expected_clause(query, expected, k):
    assert expected in _top(query, k)


def test_search_is_deterministic_and_scored():
    a = search_clauses("personal data breach intimation", k=5, embedder=EMB)
    b = search_clauses("personal data breach intimation", k=5, embedder=EMB)
    assert [(h.clause.id, h.score) for h in a] == [(h.clause.id, h.score) for h in b]
    assert all(0 <= h.score <= 1 for h in a)
    assert [h.score for h in a] == sorted((h.score for h in a), reverse=True)


def test_search_edge_cases_and_exclusion():
    assert search_clauses("", embedder=EMB) == []
    assert search_clauses("consent", k=0, embedder=EMB) == []
    top = _top("withdraw consent", k=5)
    excluded = _top("withdraw consent", k=5, exclude_ids=["act:section-6(4)"])
    assert "Section 6(4)" in top and "Section 6(4)" not in excluded


def test_related_clauses_excludes_rule_clauses_and_family():
    own = ["act:section-6(4)"]
    hits = related_clauses(own, "right to withdraw her consent at any time with comparable ease", k=3, embedder=EMB)
    ids = {h.clause.id for h in hits}
    assert len(hits) == 3 and not ids & {"act:section-6(4)", "act:section-6"}


# ---------------------------------------------------------------- DB (pgvector) ----

DB_URLS = [u.strip() for u in os.environ.get("TEST_DATABASE_URL", "").split(",") if u.strip()]

DDL = """CREATE TABLE clauses (id TEXT PRIMARY KEY, instrument TEXT, provision TEXT, parent TEXT NULL,
  heading TEXT, text TEXT, source_url TEXT, source_file TEXT, page INT, amended_by JSONB,
  amendment_note TEXT, embed_model TEXT, embedding vector({dim}))"""
INDEX_YB = "CREATE INDEX NONCONCURRENTLY clauses_embedding_idx ON clauses USING ybhnsw (embedding vector_cosine_ops)"
INDEX_PG = "CREATE INDEX clauses_embedding_idx ON clauses USING hnsw (embedding vector_cosine_ops)"


@pytest.fixture(params=DB_URLS or [None], ids=lambda u: "no-db" if u is None else u.split("@")[-1])
def db(request):
    url = request.param
    if url is None:
        pytest.skip("TEST_DATABASE_URL not set")
    schema = f"ask_test_{uuid.uuid4().hex[:10]}"
    admin = create_engine(url)
    with admin.connect() as conn:
        is_yb = "-YB-" in conn.execute(text("SELECT version()")).scalar_one()
        try:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
        except Exception:  # another test run created it concurrently
            conn.rollback()
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.commit()
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema},public"})
    try:
        with Session(engine) as session:
            session.execute(text(DDL.format(dim=EMB.dim)))
            session.execute(text(INDEX_YB if is_yb else INDEX_PG))
            session.commit()
            yield session, is_yb
            session.rollback()
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
            conn.commit()
        admin.dispose()


@pytest.mark.db
def test_db_index_and_search_match_memory(db):
    session, _ = db
    n = index_clauses(session, EMB)
    session.commit()
    assert n == session.execute(text("SELECT count(*) FROM clauses")).scalar_one() > 250
    assert index_clauses(session, EMB) == n  # upsert, not duplicate
    session.commit()
    assert session.execute(text("SELECT count(*) FROM clauses")).scalar_one() == n
    row = session.execute(text("SELECT amended_by, page FROM clauses WHERE id = 'act:section-9(1)'")).one()
    assert row[0] == ["S.O. 5458(E)"] and row[1] == 8

    db_hits = search_clauses("withdraw consent", k=3, session=session, embedder=EMB)
    assert "Section 6(4)" in [h.clause.provision for h in db_hits]
    mem_hits = search_clauses("withdraw consent", k=3, embedder=EMB)
    assert [h.clause.id for h in db_hits] == [h.clause.id for h in mem_hits]
    rel = related_clauses(["act:section-6(4)"], "withdraw her consent", k=3, session=session, embedder=EMB)
    assert len(rel) == 3 and "act:section-6(4)" not in {h.clause.id for h in rel}


@pytest.mark.db
def test_db_search_falls_back_to_memory_when_table_empty(db):
    session, _ = db
    hits = search_clauses("withdraw consent", k=3, session=session, embedder=EMB)
    assert "Section 6(4)" in [h.clause.provision for h in hits]


@pytest.mark.db
def test_db_dimension_mismatch_is_explained(db):
    session, _ = db
    with pytest.raises(ValueError, match="384-dimension"):
        index_clauses(session, HashEmbedder(128))


@pytest.mark.db
def test_db_vector_index_is_usable(db, capsys):
    session, is_yb = db
    index_clauses(session, EMB)
    session.commit()
    params = {"q": vector_literal(EMB.embed(["withdraw consent"])[0]), "m": EMB.name, "k": 10}
    plan = "\n".join(session.execute(text("EXPLAIN " + SEARCH_SQL), params).scalars())
    with capsys.disabled():
        print(f"\n[{'YugabyteDB' if is_yb else 'PostgreSQL'}] default plan uses vector index:",
              "clauses_embedding_idx" in plan)
    if is_yb:
        # Observed on YugabyteDB 2026.1: the planner picks the ybhnsw index scan by default.
        assert "Index Scan using clauses_embedding_idx" in plan
    session.execute(text("SET LOCAL enable_seqscan = off"))
    forced = "\n".join(session.execute(text("EXPLAIN " + SEARCH_SQL), params).scalars())
    assert "clauses_embedding_idx" in forced
