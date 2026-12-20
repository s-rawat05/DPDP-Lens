"""Provider-agnostic LLM client.

The LLM is a *labeller*: callers ask for output that matches a Pydantic schema and every answer is
validated with that schema before it is returned. Nothing here decides compliance.

Logging rule: we log provider, model, latency, token counts and a short request hash only.
Prompts, form text and model output are never logged, and error messages never contain them.
"""

from __future__ import annotations

import hashlib
import ipaddress
import logging
import time
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar, runtime_checkable
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
_Schema = type[BaseModel] | None

# Server-side refusal fallback (beta). Accepted by the installed anthropic SDK (2.23.0) as
# `betas=[...]` + `fallbacks="default"` on `client.beta.messages.create`.
ANTHROPIC_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    """The LLM could not give a usable answer. Messages are plain English and contain no form data."""


@runtime_checkable
class LLMClient(Protocol):
    name: str  # e.g. "anthropic/claude-opus-5-5"

    def structured(self, *, system: str, user: str, schema: type[T], max_tokens: int = 4000) -> T: ...

    def text(self, *, system: str, user: str, max_tokens: int = 1500) -> str: ...


class _Retryable(Exception):
    """A transient failure worth another attempt. Message is a short fixed reason (never content)."""


@dataclass
class _Completion:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    note: str = ""  # e.g. "fallback" when a server-side fallback model answered


def request_hash(*parts: str) -> str:
    """Short, non-reversible id for correlating log lines without logging the prompt."""
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8", "replace"))
        h.update(b"\x00")
    return h.hexdigest()[:12]


def _strip_code_fence(raw: str) -> str:
    """Some local models wrap JSON in ``` fences; remove them before validation."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


class _BaseClient:
    """Shared retry/validation/logging logic. Providers implement `_complete` (one request)."""

    provider = "base"

    def __init__(self, model: str, max_retries: int, retry_backoff_s: float = 0.5) -> None:
        self.model = model
        self.name = f"{self.provider}/{model}"
        self._max_retries = max(0, max_retries)
        self._backoff = max(0.0, retry_backoff_s)

    def _complete(self, *, system: str, user: str, max_tokens: int, schema: _Schema) -> _Completion:
        raise NotImplementedError

    def _call(self, *, system: str, user: str, max_tokens: int, schema: _Schema) -> str:
        started = time.monotonic()
        result = self._complete(system=system, user=user, max_tokens=max_tokens, schema=schema)
        log.info("llm call provider=%s model=%s latency_ms=%d input_tokens=%s output_tokens=%s req=%s%s",
                 self.provider, self.model, int((time.monotonic() - started) * 1000), result.input_tokens,
                 result.output_tokens, request_hash(system, user), f" note={result.note}" if result.note else "")
        return result.text

    def _attempts(self) -> range:
        return range(1, self._max_retries + 2)

    def _pause(self, attempt: int) -> None:
        if attempt <= self._max_retries and self._backoff:
            time.sleep(self._backoff * attempt)

    def _log_transient(self, exc: _Retryable, attempt: int) -> None:
        log.warning("llm transient failure provider=%s model=%s reason=%s attempt=%d",
                    self.provider, self.model, exc, attempt)

    def structured(self, *, system: str, user: str, schema: type[T], max_tokens: int = 4000) -> T:
        for attempt in self._attempts():
            try:
                raw = self._call(system=system, user=user, max_tokens=max_tokens, schema=schema)
                return schema.model_validate_json(_strip_code_fence(raw))
            except ValidationError as exc:
                # error_count only: exc.errors() would include the model's output.
                log.warning("llm output rejected by schema provider=%s model=%s schema=%s errors=%d attempt=%d",
                            self.provider, self.model, schema.__name__, exc.error_count(), attempt)
            except _Retryable as exc:
                self._log_transient(exc, attempt)
            self._pause(attempt)
        raise LLMError("The AI model did not return a valid answer after several attempts.")

    def text(self, *, system: str, user: str, max_tokens: int = 1500) -> str:
        for attempt in self._attempts():
            try:
                out = self._call(system=system, user=user, max_tokens=max_tokens, schema=None).strip()
                if out:
                    return out
                log.warning("llm returned empty text provider=%s model=%s attempt=%d",
                            self.provider, self.model, attempt)
            except _Retryable as exc:
                self._log_transient(exc, attempt)
            self._pause(attempt)
        raise LLMError("The AI model did not return an answer after several attempts.")


# ---- Anthropic ------------------------------------------------------------------------------


class AnthropicClient(_BaseClient):
    """Claude via the official SDK. Structured output uses `output_config.format` (json_schema).

    No temperature/top_p/top_k and no thinking config are sent: current models reject sampling
    parameters and `output_config.effort` controls cost. The API key is resolved by the SDK from
    the environment (ANTHROPIC_API_KEY) and is never read or logged here.
    """

    provider = "anthropic"

    def __init__(self, settings: Settings, *, sdk_client: Any | None = None, fallbacks: bool = True) -> None:
        super().__init__(settings.llm_model, settings.llm_max_retries, retry_backoff_s=0.0)
        self._effort = settings.llm_effort
        self._fallbacks = fallbacks
        if sdk_client is None:
            import anthropic

            sdk_client = anthropic.Anthropic(timeout=settings.llm_timeout_s, max_retries=settings.llm_max_retries)
        self._sdk = sdk_client

    def _complete(self, *, system: str, user: str, max_tokens: int, schema: _Schema) -> _Completion:
        import anthropic

        output_config: dict[str, Any] = {"effort": self._effort}
        if schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": anthropic.transform_schema(schema)}
        kwargs: dict[str, Any] = {
            "model": self.model, "max_tokens": max_tokens, "system": system, "output_config": output_config,
            "messages": [{"role": "user", "content": user}],  # no assistant prefill
        }
        if self._fallbacks:
            kwargs["betas"] = [ANTHROPIC_FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        try:
            resp = self._sdk.beta.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            # The SDK has already retried 408/409/429/5xx (max_retries) before raising.
            raise LLMError(f"The AI service returned an error (HTTP {exc.status_code}).") from None
        except anthropic.APITimeoutError:
            raise LLMError("The AI service timed out.") from None
        except anthropic.APIConnectionError:
            raise LLMError("The AI service could not be reached.") from None
        except anthropic.AnthropicError:
            raise LLMError("The AI service is not configured correctly.") from None

        stop = getattr(resp, "stop_reason", None)
        if stop == "refusal":
            raise LLMError("The AI model declined to process this form.")
        if stop in ("max_tokens", "model_context_window_exceeded"):
            raise LLMError("The AI answer was cut off before it finished.")

        # Text that precedes a `fallback` block came from a model that declined; keep only the
        # content produced after the last hand-over.
        parts: list[str] = []
        fell_back = False
        for block in getattr(resp, "content", None) or []:
            kind = getattr(block, "type", None)
            if kind == "fallback":
                parts, fell_back = [], True
            elif kind == "text":
                parts.append(getattr(block, "text", "") or "")
        usage = getattr(resp, "usage", None)
        return _Completion("".join(parts), getattr(usage, "input_tokens", None),
                           getattr(usage, "output_tokens", None), "fallback" if fell_back else "")


# ---- HTTP providers (OpenAI-compatible servers, Ollama) -------------------------------------


def _chat(system: str, user: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _post_json(http: httpx.Client, url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    try:
        resp = http.post(url, json=payload, headers=headers)
    except httpx.TimeoutException:
        raise _Retryable("timeout") from None
    except httpx.HTTPError:
        raise _Retryable("connection error") from None
    if resp.status_code == 429 or resp.status_code >= 500:
        raise _Retryable(f"HTTP {resp.status_code}")
    if resp.status_code >= 400:
        raise LLMError(f"The AI service returned an error (HTTP {resp.status_code}).")
    try:
        data = resp.json()
    except ValueError:
        raise _Retryable("response was not JSON") from None
    if not isinstance(data, dict):
        raise _Retryable("unexpected response shape")
    return data


class OpenAICompatClient(_BaseClient):
    """Any server exposing POST {base}/chat/completions (vLLM, LM Studio, llama.cpp, ...)."""

    provider = "openai_compat"

    def __init__(self, settings: Settings, *, http_client: httpx.Client | None = None,
                 retry_backoff_s: float = 0.5) -> None:
        if not settings.openai_compat_base_url:
            raise LLMError("OPENAI_COMPAT_BASE_URL is not set.")
        super().__init__(settings.llm_model, settings.llm_max_retries, retry_backoff_s)
        self._url = settings.openai_compat_base_url.rstrip("/") + "/chat/completions"
        self._api_key = settings.openai_compat_api_key
        self._http = http_client or httpx.Client(timeout=settings.llm_timeout_s)

    def _complete(self, *, system: str, user: str, max_tokens: int, schema: _Schema) -> _Completion:
        payload: dict[str, Any] = {"model": self.model, "messages": _chat(system, user), "temperature": 0,
                                   "max_tokens": max_tokens}
        if schema is not None:
            payload["response_format"] = {
                "type": "json_schema", "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            }
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        data = _post_json(self._http, self._url, payload, headers)
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError):
            raise _Retryable("unexpected response shape") from None
        if message.get("refusal"):
            raise LLMError("The AI model declined to process this form.")
        if choice.get("finish_reason") == "length":
            raise LLMError("The AI answer was cut off before it finished.")
        usage = data.get("usage") or {}
        return _Completion(message.get("content") or "", usage.get("prompt_tokens"), usage.get("completion_tokens"))


class OllamaClient(_BaseClient):
    """Local model through Ollama's /api/chat (used by OFFLINE_MODE)."""

    provider = "ollama"

    def __init__(self, settings: Settings, *, http_client: httpx.Client | None = None,
                 retry_backoff_s: float = 0.5) -> None:
        super().__init__(settings.ollama_model, settings.llm_max_retries, retry_backoff_s)
        self._url = settings.ollama_base_url.rstrip("/") + "/api/chat"
        self._http = http_client or httpx.Client(timeout=settings.llm_timeout_s)

    def _complete(self, *, system: str, user: str, max_tokens: int, schema: _Schema) -> _Completion:
        payload: dict[str, Any] = {"model": self.model, "messages": _chat(system, user), "stream": False,
                                   "options": {"temperature": 0, "num_predict": max_tokens}}
        if schema is not None:
            payload["format"] = schema.model_json_schema()
        data = _post_json(self._http, self._url, payload, {})
        message = data.get("message")
        if not isinstance(message, dict):
            raise _Retryable("unexpected response shape")
        if data.get("done_reason") == "length":
            raise LLMError("The AI answer was cut off before it finished.")
        return _Completion(message.get("content") or "", data.get("prompt_eval_count"), data.get("eval_count"))


# ---- Factory ---------------------------------------------------------------------------------


def _is_local_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    if host == "localhost" or "." not in host:  # docker service names such as "ollama"
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


def _reachable(url: str, timeout: float = 2.0) -> bool:
    try:
        return httpx.get(url, timeout=timeout).status_code < 500
    except httpx.HTTPError:
        return False


def get_llm_client(settings: Settings | None = None) -> LLMClient | None:
    """The configured LLM client, or None (keyword classifier only).

    None when LLM_PROVIDER=none, or when OFFLINE_MODE=true and no local model answers.
    In offline mode cloud APIs are never called: a local OpenAI-compatible server or Ollama is used.
    """
    s = settings or get_settings()
    if s.llm_provider == "none":
        return None
    try:
        if s.offline_mode:
            base = s.openai_compat_base_url.rstrip("/")
            if s.llm_provider == "openai_compat" and base and _is_local_url(base) and _reachable(base + "/models"):
                return OpenAICompatClient(s)
            if _reachable(s.ollama_base_url.rstrip("/") + "/api/tags"):
                return OllamaClient(s)
            log.info("offline mode: no local LLM reachable, using the keyword classifier")
            return None
        if s.llm_provider == "anthropic":
            return AnthropicClient(s)
        if s.llm_provider == "openai_compat":
            return OpenAICompatClient(s)
        if s.llm_provider == "ollama":
            return OllamaClient(s)
    except LLMError as exc:
        log.warning("llm client not configured provider=%s reason=%s", s.llm_provider, exc)
    return None
