"""The n8n webhook call carries the internal token (the n8n workflows refuse calls without it)."""

import httpx
import respx

from app.core.config import get_settings
from app.notify import n8n


def test_n8n_webhook_sends_internal_token(monkeypatch):
    monkeypatch.setenv("N8N_WEBHOOK_BASE", "http://n8n.test/webhook")
    monkeypatch.setenv("INTERNAL_API_TOKEN", "token-for-test-1234567890")
    get_settings.cache_clear()
    try:
        with respx.mock(assert_all_called=True) as mock:
            route = mock.post("http://n8n.test/webhook/request-created").mock(return_value=httpx.Response(200))
            assert n8n.notify_n8n("request-created", {"reference": "REQ-TEST01"}) is True
            assert route.calls.last.request.headers["X-Internal-Token"] == "token-for-test-1234567890"
    finally:
        get_settings.cache_clear()


def test_n8n_refusal_is_reported(monkeypatch):
    monkeypatch.setenv("N8N_WEBHOOK_BASE", "http://n8n.test/webhook")
    get_settings.cache_clear()
    try:
        with respx.mock() as mock:
            mock.post("http://n8n.test/webhook/request-created").mock(return_value=httpx.Response(403))
            assert n8n.notify_n8n("request-created", {}) is False
    finally:
        get_settings.cache_clear()
