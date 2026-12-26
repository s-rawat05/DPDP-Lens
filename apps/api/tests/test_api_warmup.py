"""Background warm-up for the single-container demo: the port opens at once, the demo login waits."""

from __future__ import annotations

import time

import pytest

from app.services import warmup


@pytest.fixture
def fresh_warmup(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(warmup, "_started", False)
    monkeypatch.setattr(warmup, "_ready", warmup.threading.Event())
    yield warmup


def test_no_warmup_means_ready() -> None:
    assert warmup.wait_until_ready(0) or warmup._ready.is_set()


def test_warmup_runs_seed_in_background(fresh_warmup, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(warmup, "_clauses_missing", lambda: False)

    def slow_seed() -> dict[str, object]:
        time.sleep(0.3)
        calls.append("seed")
        return {"created": True}

    monkeypatch.setattr("app.services.seed.seed", slow_seed)
    warmup.start_warmup(seed_demo=True)
    warmup.start_warmup(seed_demo=True)  # second call is a no-op
    assert warmup.warming_up() is True
    assert warmup.wait_until_ready(0.01) is False
    assert warmup.wait_until_ready(5) is True and warmup.warming_up() is False
    assert calls == ["seed"]


def test_warmup_failure_still_releases_waiters(fresh_warmup, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(warmup, "_clauses_missing", lambda: False)

    def broken_seed() -> dict[str, object]:
        raise RuntimeError("seed failed")

    monkeypatch.setattr("app.services.seed.seed", broken_seed)
    warmup.start_warmup(seed_demo=True)
    assert warmup.wait_until_ready(5) is True


def test_demo_login_reports_warmup_in_progress(fresh_warmup, client_factory, monkeypatch) -> None:
    """While the sample organisation is still being seeded, the demo login answers 503 with a plain
    message instead of 'not set up' (the real seed + demo login path is test_api_rules)."""
    monkeypatch.setattr(warmup, "wait_until_ready", lambda timeout: False)
    r = client_factory().post("/api/auth/demo", json={})
    assert r.status_code == 503 and "still being prepared" in r.json()["detail"]


def test_health_reports_warmup(fresh_warmup, client_factory, monkeypatch) -> None:
    assert client_factory().get("/api/health").json()["warming_up"] is False
    monkeypatch.setattr(warmup, "_started", True)  # started, not finished
    body = client_factory().get("/api/health").json()
    assert body["status"] == "ok" and body["warming_up"] is True
