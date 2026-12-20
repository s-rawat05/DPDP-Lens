"""Embedders: deterministic offline hash embedder + remote providers with mocked HTTP."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import respx

from app.core.config import Settings
from app.llm.embeddings import (
    EmbeddingError,
    HashEmbedder,
    OllamaEmbedder,
    OpenAICompatEmbedder,
    SentenceTransformersEmbedder,
    get_embedder,
)

API_DIR = Path(__file__).resolve().parents[1]


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_hash_embedder_shape_norm_and_name():
    emb = HashEmbedder(384)
    assert emb.name == "hash-384" and emb.dim == 384
    v1, v2 = emb.embed(["Withdraw consent at any time", "withdraw CONSENT at any time"])
    assert len(v1) == 384 and math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0, rel_tol=1e-9)
    assert v1 == v2  # lower-cased features
    assert emb.embed([""]) == [[0.0] * 384]


def test_hash_embedder_similarity_is_meaningful():
    emb = HashEmbedder(384)
    q, near, far = emb.embed(["withdraw my consent", "right to withdraw her consent", "salary of the Chairperson"])
    assert _cos(q, near) > _cos(q, far)


def test_hash_embedder_is_stable_across_processes():
    """blake2b, not Python's randomised hash(): another interpreter must produce identical vectors."""
    code = ("from app.llm.embeddings import HashEmbedder;"
            "print(repr(HashEmbedder(64).embed(['बच्चे की सहमति consent of a child'])[0]))")
    out = subprocess.run([sys.executable, "-c", code], cwd=API_DIR, capture_output=True, text=True, check=True,  # noqa: S603 (fixed snippet)
                         env={"PYTHONHASHSEED": "123", "PATH": ""})
    assert out.stdout.strip() == repr(HashEmbedder(64).embed(["बच्चे की सहमति consent of a child"])[0])


def test_get_embedder_hash_default_dim_from_settings():
    emb = get_embedder(Settings(embed_provider="hash", hash_embed_dim=128))
    assert isinstance(emb, HashEmbedder) and emb.dim == 128 and emb.name == "hash-128"


def test_get_embedder_providers():
    assert isinstance(get_embedder(Settings(embed_provider="ollama", embed_model="nomic-embed-text")), OllamaEmbedder)
    assert isinstance(get_embedder(Settings(embed_provider="sentence_transformers")), SentenceTransformersEmbedder)
    with pytest.raises(EmbeddingError):
        get_embedder(Settings(embed_provider="openai_compat", openai_compat_base_url=""))
    emb = get_embedder(Settings(embed_provider="openai_compat", openai_compat_base_url="http://llm.test/v1",
                                embed_model="text-embedding-test"))
    assert isinstance(emb, OpenAICompatEmbedder)


@respx.mock
def test_ollama_embedder_posts_batches_and_reads_dim():
    def reply(request: httpx.Request) -> httpx.Response:
        n = len(json.loads(request.content)["input"])
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2, 0.3]] * n})

    route = respx.post("http://ollama.test:11434/api/embed").mock(side_effect=reply)
    emb = OllamaEmbedder("http://ollama.test:11434/", "nomic-embed-text")
    vecs = emb.embed([f"text {i}" for i in range(70)])  # two batches (64 + 6)
    assert len(vecs) == 70 and route.call_count == 2 and emb.dim == 3 and emb.name == "ollama/nomic-embed-text"


@respx.mock
def test_ollama_embedder_errors_are_friendly():
    respx.post("http://ollama.test/api/embed").mock(return_value=httpx.Response(500, json={"error": "boom"}))
    with pytest.raises(EmbeddingError, match="returned an error"):
        OllamaEmbedder("http://ollama.test", "m").embed(["x"])
    respx.post("http://slow.test/api/embed").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(EmbeddingError, match="did not answer in time"):
        OllamaEmbedder("http://slow.test", "m", timeout=0.1).embed(["x"])
    respx.post("http://bad.test/api/embed").mock(return_value=httpx.Response(200, json={"nope": 1}))
    with pytest.raises(EmbeddingError, match="unexpected reply"):
        OllamaEmbedder("http://bad.test", "m").embed(["x"])


@respx.mock
def test_openai_compat_embedder_sorts_by_index_and_sends_key():
    route = respx.post("http://llm.test/v1/embeddings").mock(return_value=httpx.Response(200, json={
        "data": [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1.0, 0.0]}]}))
    emb = OpenAICompatEmbedder("http://llm.test/v1", "text-embedding-test", api_key="sk-test")
    assert emb.embed(["a", "b"]) == [[1.0, 0.0], [0.0, 1.0]]
    assert route.calls.last.request.headers["Authorization"] == "Bearer sk-test"
    assert emb.dim == 2


def test_sentence_transformers_missing_gives_clear_error():
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        with pytest.raises(EmbeddingError, match="sentence-transformers"):
            SentenceTransformersEmbedder("sentence-transformers/all-MiniLM-L6-v2").embed(["x"])
    else:
        pytest.skip("sentence-transformers is installed")
