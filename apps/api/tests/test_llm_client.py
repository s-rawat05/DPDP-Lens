"""Tests for app.llm.client (no network: fake SDK objects and mock HTTP transports)."""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import httpx2
import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.llm import client as client_mod
from app.llm.client import (
    ANTHROPIC_FALLBACK_BETA,
    AnthropicClient,
    LLMClient,
    LLMError,
    OllamaClient,
    OpenAICompatClient,
    get_llm_client,
    request_hash,
)
from app.schemas.classify import DataType


class Answer(BaseModel):
    data_type: DataType
    note: str


GOOD = json.dumps({"data_type": "email", "note": "ok"})
OFF_ENUM = json.dumps({"data_type": "totally_compliant", "note": "ok"})
PROMPT_MARKER = "PRIVATE-PROMPT-TEXT riya@example.org"


def settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {"_env_file": None, "llm_provider": "anthropic", "llm_max_retries": 2}
    base.update(kw)
    return Settings(**base)


def message(*blocks: Any, stop: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(stop_reason=stop, content=list(blocks),
                           usage=SimpleNamespace(input_tokens=11, output_tokens=7))


def text_block(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


class FakeSDK:
    """Mimics `anthropic.Anthropic().beta.messages.create`."""

    def __init__(self, *responses: Any) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        return item


# ---- Anthropic ------------------------------------------------------------------------------


def test_anthropic_structured_request_shape() -> None:
    sdk = FakeSDK(message(text_block(GOOD)))
    llm = AnthropicClient(settings(llm_effort="low"), sdk_client=sdk)
    out = llm.structured(system="sys", user="usr", schema=Answer)
    assert out == Answer(data_type=DataType.email, note="ok")
    assert isinstance(llm, LLMClient)
    assert llm.name == "anthropic/claude-opus-5-5"
    call = sdk.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["system"] == "sys"
    assert call["messages"] == [{"role": "user", "content": "usr"}]  # no assistant prefill
    assert call["output_config"]["effort"] == "low"
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert "data_type" in json.dumps(call["output_config"]["format"]["schema"])
    assert call["betas"] == [ANTHROPIC_FALLBACK_BETA]
    assert call["fallbacks"] == "default"
    for banned in ("temperature", "top_p", "top_k", "thinking", "output_format"):
        assert banned not in call


def test_anthropic_refusal_raises_without_retry() -> None:
    sdk = FakeSDK(message(text_block(""), stop="refusal"))
    with pytest.raises(LLMError, match="declined"):
        AnthropicClient(settings(), sdk_client=sdk).structured(system="s", user="u", schema=Answer)
    assert len(sdk.calls) == 1


def test_anthropic_max_tokens_raises() -> None:
    sdk = FakeSDK(message(text_block('{"data_type": "em'), stop="max_tokens"))
    with pytest.raises(LLMError, match="cut off"):
        AnthropicClient(settings(), sdk_client=sdk).structured(system="s", user="u", schema=Answer)


def test_anthropic_invalid_output_is_retried_then_succeeds() -> None:
    sdk = FakeSDK(message(text_block(OFF_ENUM)), message(text_block(GOOD)))
    out = AnthropicClient(settings(), sdk_client=sdk).structured(system="s", user="u", schema=Answer)
    assert out.data_type == DataType.email
    assert len(sdk.calls) == 2


def test_anthropic_invalid_output_gives_up_after_max_retries() -> None:
    sdk = FakeSDK(message(text_block(OFF_ENUM)))
    with pytest.raises(LLMError):
        AnthropicClient(settings(llm_max_retries=2), sdk_client=sdk).structured(system="s", user="u", schema=Answer)
    assert len(sdk.calls) == 3


def test_anthropic_keeps_only_text_after_fallback_block() -> None:
    sdk = FakeSDK(message(text_block("partial from declined model"), SimpleNamespace(type="fallback"),
                          text_block(GOOD)))
    out = AnthropicClient(settings(), sdk_client=sdk).structured(system="s", user="u", schema=Answer)
    assert out.note == "ok"


def test_anthropic_api_errors_become_llm_error() -> None:
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    errors = [
        anthropic.APIConnectionError(request=req),
        anthropic.APITimeoutError(request=req),
        anthropic.BadRequestError("bad", response=httpx2.Response(400, request=req), body=None),
    ]
    for err in errors:
        with pytest.raises(LLMError):
            AnthropicClient(settings(), sdk_client=FakeSDK(err)).structured(system="s", user="u", schema=Answer)


def test_anthropic_text_has_no_format() -> None:
    sdk = FakeSDK(message(text_block("  Hindi text  ")))
    assert AnthropicClient(settings(), sdk_client=sdk).text(system="s", user="u") == "Hindi text"
    assert "format" not in sdk.calls[0]["output_config"]


def test_anthropic_wire_request_through_real_sdk() -> None:
    """The installed SDK really sends betas/fallbacks/output_config (checked at the HTTP layer)."""
    seen: dict[str, Any] = {}

    def handler(req: httpx2.Request) -> httpx2.Response:
        seen["headers"], seen["body"] = dict(req.headers), json.loads(req.content)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": GOOD}], "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 5, "output_tokens": 3},
        })

    sdk = anthropic.Anthropic(api_key="test-key-not-real", base_url="http://anthropic.test", max_retries=0,
                              http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    out = AnthropicClient(settings(), sdk_client=sdk).structured(system="s", user="u", schema=Answer)
    assert out.data_type == DataType.email
    assert ANTHROPIC_FALLBACK_BETA in seen["headers"]["anthropic-beta"]
    body = seen["body"]
    assert body["fallbacks"] == "default"
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(body)


def test_logs_never_contain_prompt_or_output(caplog: pytest.LogCaptureFixture) -> None:
    secret_output = json.dumps({"data_type": "email", "note": "OUTPUT-SECRET"})
    sdk = FakeSDK(message(text_block(OFF_ENUM.replace("ok", "OUTPUT-SECRET"))), message(text_block(secret_output)))
    with caplog.at_level(logging.DEBUG, logger="app.llm"):
        AnthropicClient(settings(), sdk_client=sdk).structured(system=PROMPT_MARKER, user=PROMPT_MARKER, schema=Answer)
    assert "provider=anthropic" in caplog.text
    assert "PRIVATE-PROMPT" not in caplog.text and "OUTPUT-SECRET" not in caplog.text and "riya@" not in caplog.text


# ---- HTTP providers --------------------------------------------------------------------------


def http_client(responses: list[httpx.Response], seen: list[httpx.Request]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return responses.pop(0) if len(responses) > 1 else responses[0]

    return httpx.Client(transport=httpx.MockTransport(handler))


def openai_ok(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                                     "usage": {"prompt_tokens": 9, "completion_tokens": 4}})


def compat_settings(**kw: Any) -> Settings:
    return settings(llm_provider="openai_compat", openai_compat_base_url="http://llm.local/v1",
                    openai_compat_api_key="test-key-not-real", llm_model="local-model", **kw)


def test_openai_compat_request_and_parse() -> None:
    seen: list[httpx.Request] = []
    llm = OpenAICompatClient(compat_settings(), http_client=http_client([openai_ok(GOOD)], seen), retry_backoff_s=0)
    assert llm.structured(system="s", user="u", schema=Answer).data_type == DataType.email
    req = seen[0]
    assert str(req.url) == "http://llm.local/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer test-key-not-real"
    body = json.loads(req.content)
    assert body["temperature"] == 0
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["name"] == "Answer"
    assert body["messages"][0] == {"role": "system", "content": "s"}


def test_openai_compat_retries_server_errors_and_bad_output() -> None:
    seen: list[httpx.Request] = []
    responses = [httpx.Response(503), openai_ok("```json\n" + OFF_ENUM + "\n```"), openai_ok("```json\n" + GOOD + "\n```")]
    llm = OpenAICompatClient(compat_settings(), http_client=http_client(responses, seen), retry_backoff_s=0)
    assert llm.structured(system="s", user="u", schema=Answer).note == "ok"
    assert len(seen) == 3


def test_openai_compat_client_error_is_not_retried() -> None:
    seen: list[httpx.Request] = []
    llm = OpenAICompatClient(compat_settings(), http_client=http_client([httpx.Response(401)], seen), retry_backoff_s=0)
    with pytest.raises(LLMError, match="401"):
        llm.structured(system="s", user="u", schema=Answer)
    assert len(seen) == 1


def test_openai_compat_refusal() -> None:
    seen: list[httpx.Request] = []
    resp = httpx.Response(200, json={"choices": [{"message": {"content": None, "refusal": "no"}, "finish_reason": "stop"}]})
    llm = OpenAICompatClient(compat_settings(), http_client=http_client([resp], seen), retry_backoff_s=0)
    with pytest.raises(LLMError, match="declined"):
        llm.structured(system="s", user="u", schema=Answer)


def test_ollama_request_and_off_enum_rejected() -> None:
    seen: list[httpx.Request] = []
    bad = httpx.Response(200, json={"message": {"content": OFF_ENUM}, "done_reason": "stop"})
    llm = OllamaClient(settings(llm_provider="ollama", ollama_model="llama3.1:8b"),
                       http_client=http_client([bad], seen), retry_backoff_s=0)
    with pytest.raises(LLMError):
        llm.structured(system="s", user="u", schema=Answer)
    assert len(seen) == 3  # 1 + llm_max_retries
    body = json.loads(seen[0].content)
    assert body["model"] == "llama3.1:8b" and body["stream"] is False
    assert body["options"]["temperature"] == 0
    assert body["format"]["properties"]["data_type"]
    assert str(seen[0].url) == "http://localhost:11434/api/chat"


def test_ollama_connection_error_becomes_llm_error() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=req)

    llm = OllamaClient(settings(llm_provider="ollama"), http_client=httpx.Client(transport=httpx.MockTransport(handler)),
                       retry_backoff_s=0)
    with pytest.raises(LLMError):
        llm.text(system="s", user="u")


# ---- Factory and helpers ---------------------------------------------------------------------


def test_get_llm_client_by_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    assert get_llm_client(settings(llm_provider="none")) is None
    assert isinstance(get_llm_client(settings(llm_provider="anthropic")), AnthropicClient)
    assert isinstance(get_llm_client(settings(llm_provider="ollama")), OllamaClient)
    assert isinstance(get_llm_client(compat_settings()), OpenAICompatClient)
    assert get_llm_client(settings(llm_provider="openai_compat", openai_compat_base_url="")) is None


def test_get_llm_client_offline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_mod, "_reachable", lambda url, timeout=2.0: False)
    assert get_llm_client(settings(offline_mode=True, llm_provider="anthropic")) is None
    assert get_llm_client(settings(offline_mode=True, llm_provider="ollama")) is None
    monkeypatch.setattr(client_mod, "_reachable", lambda url, timeout=2.0: url.endswith("/api/tags"))
    # Offline mode never uses a cloud API, even if the provider is anthropic.
    assert isinstance(get_llm_client(settings(offline_mode=True, llm_provider="anthropic")), OllamaClient)
    assert get_llm_client(settings(offline_mode=True, llm_provider="none")) is None


def test_offline_mode_uses_local_openai_compat_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_mod, "_reachable", lambda url, timeout=2.0: url.endswith("/models"))
    local = settings(offline_mode=True, llm_provider="openai_compat", openai_compat_base_url="http://127.0.0.1:8000/v1")
    assert isinstance(get_llm_client(local), OpenAICompatClient)
    remote = settings(offline_mode=True, llm_provider="openai_compat", openai_compat_base_url="https://api.example.com/v1")
    assert get_llm_client(remote) is None


def test_request_hash_is_short_and_stable() -> None:
    assert request_hash("a", "b") == request_hash("a", "b")
    assert request_hash("a", "b") != request_hash("ab", "")
    assert len(request_hash("x")) == 12
