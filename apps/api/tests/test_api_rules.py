"""Rules index, RULES.md export, Why? (deterministic clause lookup + related clauses), clauses, Ask,
clause indexing into pgvector, and the idempotent demo seed."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.db
DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."


@pytest.fixture
def user(signup):
    pytest.importorskip("app.rules.loader")
    return signup("Rules Reader Org")


def test_rules_index_and_export(user) -> None:
    idx = user.get("/api/rules").json()
    assert idx["version"] and len(idx["rules"]) >= 15
    rule = next(r for r in idx["rules"] if r["id"] == "R-NECESSITY")
    assert rule["refs"][0]["provision"] == "Section 6(1)" and rule["effective_from"] == "2027-05-13"
    md = user.get("/api/rules/export.md")
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert "unverified until" in md.text and "R-NECESSITY" in md.text and DISCLAIMER in md.text


def test_why_uses_official_clause_text(client) -> None:
    pytest.importorskip("app.ask.clauses")
    r = client.get("/api/why/R-NECESSITY")  # public legal data: no sign-in needed
    assert r.status_code == 200, r.text
    why = r.json()
    assert why["rule"]["id"] == "R-NECESSITY" and why["verified"] is False
    clause = why["clauses"][0]["clause"]
    assert clause is not None and clause["provision"].startswith("Section 6")
    from app.core.config import REPO_ROOT

    act_text = " ".join((REPO_ROOT / "legal" / "act.txt").read_text(encoding="utf-8").split())
    assert " ".join(clause["text"].split())[:60] in act_text  # verbatim from the official PDF extraction
    assert 0 < len(why["related"]) <= 3
    own = {c["clause"]["id"] for c in why["clauses"] if c["clause"]}
    assert not own & {h["clause"]["id"] for h in why["related"]}
    assert client.get("/api/why/R-DOES-NOT-EXIST").status_code == 404


def test_clause_and_ask(user) -> None:
    pytest.importorskip("app.ask.answer")
    why = user.get("/api/why/R-CONTACT").json()
    cid = next(c["clause"]["id"] for c in why["clauses"] if c["clause"])
    clause = user.get(f"/api/clauses/{cid}").json()
    assert clause["id"] == cid and clause["source_file"].startswith("legal/")
    assert user.get("/api/clauses/nope").status_code == 404
    ans = user.post("/api/ask", json={"question": "How quickly must a grievance be answered?"}).json()
    assert ans["disclaimer"] == DISCLAIMER and ans["mode"] in ("llm", "extractive")
    assert isinstance(ans["citations"], list)
    assert user.post("/api/ask", json={"question": ""}).status_code == 422


def test_index_clauses_into_pgvector_then_why_uses_db(user) -> None:
    pytest.importorskip("app.ask.search")
    from sqlalchemy import text

    from app.db.session import new_session
    from app.services.clauses_index import clauses_indexed, index_clauses

    count = index_clauses()
    assert count > 50
    with new_session() as s:
        assert s.execute(text("SELECT count(*) FROM clauses")).scalar() == count
        assert clauses_indexed(s, ttl_s=0)
    why = user.get("/api/why/R-WITHDRAWAL").json()
    assert why["related"] and all(h["clause"]["text"] for h in why["related"])
    assert index_clauses() == count  # idempotent upsert


def test_seed_is_idempotent_and_demo_login_works(client_factory) -> None:
    pytest.importorskip("app.fix.service")
    from app.services.seed import SAMPLE_SLUG, seed

    first = seed()
    second = seed()
    assert first["created"] is True and second == {"org_slug": SAMPLE_SLUG, "created": False}
    c = client_factory()
    me = c.post("/api/auth/demo", json={}).json()
    assert me["org"]["slug"] == SAMPLE_SLUG and me["org"]["is_sample"] is True
    assert me["org"]["contact_email"] == "fest-committee@example.edu"
    scans = c.get("/api/scans").json()
    assert len(scans) == 1 and scans[0]["status"] == "fixed" and scans[0]["score"] == first["score"]
    report = c.get(f"/api/reports/{scans[0]['report_id']}").json()
    assert report["sample"] is True
    notices = c.get("/api/notices").json()
    assert len(notices) == 1 and notices[0]["published_at"] and notices[0]["consents_given"] == 0
    assert c.get("/api/consents").json() == [] and c.get("/api/requests").json() == []
    pn = client_factory().get(notices[0]["public_url"].replace("http://testserver", ""),
                              headers={"Accept": "application/json"})
    assert pn.status_code == 200 and pn.json()["org_name"] == "GEHU Fest Committee"
