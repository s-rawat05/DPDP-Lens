"""Shared fixtures for API tests (owned by the api area).

`app` / `client` need TEST_DATABASE_URL (PostgreSQL+pgvector or YugabyteDB) and are skipped
without it. Each test session gets a fresh schema (dropped afterwards), JOBS_MODE=inline,
EMAIL_MODE=outbox, LLM_PROVIDER=none and no n8n. Fixtures are lazy: other areas' tests are
unaffected unless they request them.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator

import pytest

TEST_ENV = {
    "APP_ENV": "test",
    "JOBS_MODE": "inline",
    "EMAIL_MODE": "outbox",
    "LLM_PROVIDER": "none",
    "OFFLINE_MODE": "false",
    "EMBED_PROVIDER": "hash",
    "N8N_WEBHOOK_BASE": "",
    "INTERNAL_SCHEDULER": "false",
    "SERVE_WEB": "false",
    "DEMO_MODE": "true",
    "PUBLIC_BASE_URL": "http://testserver",
    "WEB_ORIGIN": "http://localhost:5173",
    "INTERNAL_API_TOKEN": "test-internal-token",
    "JWT_SECRET": "test-secret-for-the-api-test-session-only",
    "ENCRYPTION_KEY": "",
    "PUBLIC_RATE_LIMIT_PER_MIN": "1000",
}


def with_search_path(url: str, schema: str) -> str:
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}options=-csearch_path%3D{schema},public"


@pytest.fixture(scope="session")
def api_db_url() -> Iterator[str]:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        pytest.skip("TEST_DATABASE_URL is not set")
    from sqlalchemy import create_engine

    schema = "t_api_" + uuid.uuid4().hex[:10]
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        try:
            conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
        except Exception:  # noqa: BLE001,S110 - created concurrently by another session
            pass
    try:
        yield with_search_path(base, schema)
    finally:
        from app.db.session import dispose_all

        dispose_all()
        with admin.connect() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        admin.dispose()


@pytest.fixture(scope="session")
def app(api_db_url: str) -> Iterator[object]:
    from app.core.config import get_settings

    env = {**TEST_ENV, "DATABASE_URL": api_db_url}
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    get_settings.cache_clear()
    try:
        from app.db.migrate import apply_migrations
        from app.db.session import get_engine
        from app.main import create_app

        apply_migrations(get_engine(api_db_url))
        yield create_app()
    finally:
        from app.jobs.queue import wait_for_inline_jobs

        try:
            wait_for_inline_jobs(timeout=30)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            get_settings.cache_clear()


@pytest.fixture
def client_factory(app: object) -> Iterator[Callable[[], object]]:
    """Make independent TestClients (each has its own cookie jar, i.e. its own signed-in user)."""
    from fastapi.testclient import TestClient

    clients: list[TestClient] = []

    def make(**kwargs: object) -> TestClient:
        c = TestClient(app, **kwargs)  # type: ignore[arg-type]
        c.__enter__()
        clients.append(c)
        return c

    yield make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def client(client_factory: Callable[[], object]) -> object:
    return client_factory()


@pytest.fixture
def signup(client_factory: Callable[..., object]) -> Callable[..., object]:
    """signup(org_name=..., org_type=...) -> a TestClient signed in as the owner of a new org."""

    def _signup(org_name: str = "Test Org", org_type: str = "educational_institution") -> object:
        c = client_factory()
        email = f"owner-{uuid.uuid4().hex[:10]}@example.com"
        resp = c.post("/api/auth/signup", json={"email": email, "password": "a-long-password",  # type: ignore[attr-defined]
                                                "org_name": org_name, "org_type": org_type})
        assert resp.status_code == 200, resp.text
        c.test_email = email  # type: ignore[attr-defined]
        return c

    return _signup


# ---- Google Form flow helper (parser monkeypatched to the golden fixture; no network) ---------------

GOLDEN_URL = "https://docs.google.com/forms/d/e/1FAIpQLSdpdpLensSampleForm/viewform"


def load_golden() -> dict[str, object]:
    import json

    from app.core.config import REPO_ROOT

    return json.loads((REPO_ROOT / "fixtures" / "fest_registration_form.json").read_text(encoding="utf-8"))


def golden_form(url: str = GOLDEN_URL) -> object:
    from app.schemas.form import NormalisedForm

    data = load_golden()
    form = NormalisedForm.model_validate(data["form"])
    form.source_url = url
    return form.with_hash()


def read_sse(client: object, scan_id: str) -> list[tuple[str, dict[str, object]]]:
    """Read the scan's SSE stream to the end; returns [(event, data), ...]."""
    import json

    out: list[tuple[str, dict[str, object]]] = []
    event = None
    with client.stream("GET", f"/api/scans/{scan_id}/events") as resp:  # type: ignore[attr-defined]
        assert resp.status_code == 200, resp.read()
        for line in resp.iter_lines():
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:") and event:
                out.append((event, json.loads(line.split(":", 1)[1].strip())))
                event = None
    return out


@pytest.fixture
def golden_flow(monkeypatch: pytest.MonkeyPatch) -> Callable[..., dict[str, object]]:
    """run(client, publish=True) -> ids of a scanned, reviewed, checked, fixed (and published) golden form."""
    pytest.importorskip("app.classify.service")
    pytest.importorskip("app.rules.engine")
    pytest.importorskip("app.fix.service")
    pytest.importorskip("app.security.ssrf")
    from app.services import external

    monkeypatch.setattr(external, "fetch_google_form", lambda url: golden_form(url))

    def run(c: object, *, publish: bool = True) -> dict[str, object]:
        data = load_golden()
        r = c.post("/api/scans", json={"source_type": "google_form", "url": GOLDEN_URL})  # type: ignore[attr-defined]
        assert r.status_code == 202, r.text
        scan_id = r.json()["scan_id"]
        events = read_sse(c, scan_id)
        assert ("status", {"status": "awaiting_review"}) in events, events
        r = c.patch(f"/api/scans/{scan_id}", json={"purpose": data["purpose"],  # type: ignore[attr-defined]
                                                   "context_answers": data["context_answers"]})
        assert r.status_code == 200, r.text
        for fid, answer in data["necessity_answers"].items():  # type: ignore[union-attr]
            r = c.patch(f"/api/scans/{scan_id}/fields/{fid}", json={"answer": answer})  # type: ignore[attr-defined]
            assert r.status_code == 200, r.text
        r = c.post(f"/api/scans/{scan_id}/check", json={})  # type: ignore[attr-defined]
        assert r.status_code == 200, r.text
        report_id = r.json()["report_id"]
        r = c.post(f"/api/reports/{report_id}/fix", json={})  # type: ignore[attr-defined]
        assert r.status_code == 200, r.text
        fix = r.json()
        out: dict[str, object] = {"scan_id": scan_id, "report_id": report_id, "fix_id": fix["id"],
                                  "notice_id": fix["notice_id"], "events": events, "fix": fix}
        if publish:
            r = c.post(f"/api/notices/{fix['notice_id']}/publish", json={})  # type: ignore[attr-defined]
            assert r.status_code == 200, r.text
            out["public_url"] = r.json()["public_url"]
        return out

    return run


@pytest.fixture
def golden() -> dict[str, object]:
    return load_golden()


@pytest.fixture
def make_golden_form() -> Callable[..., object]:
    return golden_form


@pytest.fixture
def sse() -> Callable[..., list[tuple[str, dict[str, object]]]]:
    return read_sse
