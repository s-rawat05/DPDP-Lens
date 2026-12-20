"""Best-effort webhooks to n8n (N8N_WEBHOOK_BASE). Never raises; returns whether n8n accepted."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)
TIMEOUT_S = 3.0


def n8n_enabled() -> bool:
    return bool(get_settings().n8n_webhook_base.strip())


def post_json(url: str, payload: dict[str, Any]) -> bool:
    # The n8n webhooks only accept calls carrying the shared internal token.
    headers = {"X-Internal-Token": get_settings().internal_api_token}
    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=TIMEOUT_S)
        return 200 <= resp.status_code < 300
    except httpx.HTTPError as exc:
        log.warning("n8n webhook failed (%s)", type(exc).__name__)
        return False


def notify_n8n(event: str, payload: dict[str, Any]) -> bool:
    """POST payload to {N8N_WEBHOOK_BASE}/{event}. False when disabled or on any error."""
    base = get_settings().n8n_webhook_base.strip().rstrip("/")
    if not base:
        return False
    ok = post_json(f"{base}/{event}", payload)
    if not ok:
        log.warning("n8n did not accept the %s event; falling back to sending email directly", event)
    return ok
