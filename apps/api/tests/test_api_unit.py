"""Unit tests for API helpers that need no database."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from app.api.middleware import origin_of
from app.db.migrate import render, split_statements
from app.ledger.crypto import (
    decrypt_contact,
    encrypt_contact,
    looks_like_email,
    make_reference,
    mask_contact,
    principal_ref,
)
from app.ledger.requests import IST, days_left, deadline_state
from app.security.auth import create_session_token, decode_session_token, hash_password, verify_password
from app.security.ratelimit import RateLimiter
from app.services.orgs import slugify
from app.services.reminders import stage_for
from app.services.scan_job import describe_classifier


def test_principal_ref_is_salted_normalised_hash() -> None:
    a = principal_ref("salt-1", " Asha@Example.COM ")
    assert a == principal_ref("salt-1", "asha@example.com")
    assert a != principal_ref("salt-2", "asha@example.com")
    assert re.fullmatch(r"[0-9a-f]{24}", a)


def test_contact_encryption_and_masking() -> None:
    token = encrypt_contact("asha@example.com")
    assert "asha" not in token and decrypt_contact(token) == "asha@example.com"
    assert decrypt_contact("garbage") is None and decrypt_contact(None) is None
    assert mask_contact("asha@gmail.com") == "a***@gmail.com"
    assert mask_contact("+91 98765 43210") == "********3210"
    assert mask_contact(None) == "(removed)"
    assert looks_like_email("a@b.co") and not looks_like_email("98765 43210")


def test_reference_format() -> None:
    refs = {make_reference() for _ in range(200)}
    assert len(refs) > 190
    assert all(re.fullmatch(r"REQ-[2-9A-HJ-NP-Z]{6}", r) for r in refs)


def test_deadline_states_in_ist() -> None:
    now = datetime(2026, 12, 20, 20, 0, tzinfo=UTC)  # 01:30 on 21 Dec in India
    assert days_left(now + timedelta(days=1), now) == 1
    due_ist_today = datetime(2026, 12, 21, 23, 0, tzinfo=IST)
    assert days_left(due_ist_today, now) == 0
    assert deadline_state("open", 8) == "ok"
    assert deadline_state("open", 7) == "soon"
    assert deadline_state("in_progress", -1) == "overdue"
    assert deadline_state("closed", -5) == "closed"
    assert [stage_for(x) for x in (9, 7, 2, 1, 0, -1)] == [None, "t7", "t7", "t1", "t1", "overdue"]


def test_password_and_session_token() -> None:
    import uuid

    h = hash_password("a-long-password")
    assert verify_password(h, "a-long-password") and not verify_password(h, "wrong")
    assert not verify_password("not-a-hash", "x")
    uid, oid = uuid.uuid4(), uuid.uuid4()
    claims = decode_session_token(create_session_token(uid, oid, "owner"))
    assert claims and claims["sub"] == str(uid) and claims["org"] == str(oid) and claims["role"] == "owner"
    assert decode_session_token("x.y.z") is None


def test_rate_limiter_bucket() -> None:
    rl = RateLimiter(2)
    assert rl.hit("k") and rl.hit("k") and not rl.hit("k")
    assert rl.hit("other")


def test_migration_helpers() -> None:
    sql = "-- comment; ignored\nCREATE TABLE a (x INT);\n\nCREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS i ON a (x);\n"
    stmts = split_statements(sql)
    assert stmts == ["CREATE TABLE a (x INT)", "CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS i ON a (x)"]
    assert render(stmts[1], yugabyte=True).startswith("CREATE INDEX NONCONCURRENTLY IF")
    assert render(stmts[1], yugabyte=False) == "CREATE INDEX  IF NOT EXISTS i ON a (x)"


def test_init_migration_has_no_stray_semicolons() -> None:
    from app.db.migrate import migration_files

    for path in migration_files():
        for stmt in split_statements(path.read_text()):
            assert ";" not in stmt, stmt[:80]


def test_small_helpers() -> None:
    assert slugify("GEHU Fest Committee!") == "gehu-fest-committee"
    assert slugify("हिंदी").startswith("org-")
    assert origin_of("https://lens.example.org/app?x=1") == "https://lens.example.org"
    assert describe_classifier("keyword") == "offline keyword classifier"
    assert "claude" in describe_classifier("llm:anthropic/claude-opus-5-5")


def test_rules_markdown_header() -> None:
    import pytest

    pytest.importorskip("app.rules.loader")
    from app.rules.loader import load_ruleset
    from app.services.rules_md import rules_markdown

    rs = load_ruleset()
    md = rules_markdown(rs)
    assert "unverified until its `verified_by` field is filled in" in md
    assert all(f"## {r.id}:" in md for r in rs.rules)
    assert md.rstrip().endswith("DPDP Lens is a compliance aid, not legal advice.")
