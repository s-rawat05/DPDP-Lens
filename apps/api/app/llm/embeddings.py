"""Provider-agnostic text embedders.

* hash (default): deterministic feature hashing, no downloads, works offline.
* sentence_transformers: local model (optional heavy dependency, imported lazily).
* ollama: POST {ollama_base_url}/api/embed
* openai_compat: POST {openai_compat_base_url}/embeddings

Texts sent to remote embedders are public legal clauses or user questions; we never log them.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
import unicodedata
from collections import Counter
from typing import Any, Protocol, runtime_checkable

import httpx

from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 30.0
BATCH_SIZE = 64


class EmbeddingError(RuntimeError):
    """Embedding failed; the message is safe to show to a user."""


@runtime_checkable
class Embedder(Protocol):
    name: str

    @property
    def dim(self) -> int: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


_WORD = re.compile(r"(?:[^\W_]|[\u0900-\u097F])+", re.UNICODE)  # keeps Devanagari matras


def _l2(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm > 0 else vec


class HashEmbedder:
    """Signed feature hashing of word unigrams, word bigrams and character 4-grams.

    Uses blake2b (stable across processes and platforms, unlike Python's hash()), log-scaled term
    counts and L2 normalisation, so cosine similarity == dot product.
    """

    WEIGHTS = {"w": 1.0, "b": 0.7, "c": 0.35}

    def __init__(self, dim: int = 384) -> None:
        if dim < 16:
            raise ValueError("hash embedding dimension must be at least 16")
        self._dim = dim
        self.name = f"hash-{dim}"

    @property
    def dim(self) -> int:
        return self._dim

    @staticmethod
    def features(text: str) -> Counter[str]:
        words = _WORD.findall(unicodedata.normalize("NFKC", text).lower())
        feats: Counter[str] = Counter()
        for w in words:
            feats["w:" + w] += 1
            padded = f" {w} "
            for i in range(max(1, len(padded) - 3)):
                feats["c:" + padded[i:i + 4]] += 1
        for a, b in zip(words, words[1:], strict=False):
            feats[f"b:{a} {b}"] += 1
        return feats

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        for feat, count in self.features(text).items():
            digest = int.from_bytes(hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest(), "big")
            idx = digest % self._dim
            sign = 1.0 if (digest >> 63) & 1 else -1.0
            vec[idx] += sign * self.WEIGHTS[feat[0]] * (1.0 + math.log(count))
        return _l2(vec)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


class SentenceTransformersEmbedder:
    def __init__(self, model_name: str) -> None:
        self.name = model_name
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer  # noqa: PLC0415
            except ImportError as exc:
                raise EmbeddingError(
                    "Local embeddings need the optional 'sentence-transformers' package. "
                    "Install it or set EMBED_PROVIDER=hash.") from exc
            try:
                self._model = SentenceTransformer(self.name)
            except Exception as exc:  # model download / load problems
                raise EmbeddingError(f"Could not load the embedding model '{self.name}'.") from exc
        return self._model

    @property
    def dim(self) -> int:
        return int(self._load().get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vecs = self._load().encode(texts, normalize_embeddings=True, batch_size=BATCH_SIZE)
        return [[float(x) for x in v] for v in vecs]


class _RemoteEmbedder:
    """Shared batching, timeout and response checking for HTTP embedders."""

    def __init__(self, name: str, timeout: float, client: httpx.Client | None = None) -> None:
        self.name = name
        self._timeout = timeout
        self._client = client
        self._dim: int | None = None

    def _post(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            resp = client.post(url, json=payload, headers=headers or {})
        except httpx.TimeoutException as exc:
            raise EmbeddingError(f"The embedding service ({self.name}) did not answer in time.") from exc
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"Could not reach the embedding service ({self.name}).") from exc
        finally:
            if self._client is None:
                client.close()
        if resp.status_code >= 400:
            log.warning("embedding service %s returned HTTP %s", self.name, resp.status_code)
            raise EmbeddingError(f"The embedding service ({self.name}) returned an error ({resp.status_code}).")
        try:
            return resp.json()
        except ValueError as exc:
            raise EmbeddingError(f"The embedding service ({self.name}) sent an unreadable reply.") from exc

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i:i + BATCH_SIZE]
            vecs = self._embed_batch(batch)
            if len(vecs) != len(batch) or any(not isinstance(v, list) or not v for v in vecs):
                raise EmbeddingError(f"The embedding service ({self.name}) sent an unexpected reply.")
            out.extend([[float(x) for x in v] for v in vecs])
        if out:
            dims = {len(v) for v in out}
            if len(dims) != 1 or (self._dim is not None and dims != {self._dim}):
                raise EmbeddingError(f"The embedding service ({self.name}) changed vector size.")
            self._dim = dims.pop()
        return out

    @property
    def dim(self) -> int:
        if self._dim is None:
            self.embed(["dimension probe"])
        assert self._dim is not None
        return self._dim


class OllamaEmbedder(_RemoteEmbedder):
    def __init__(self, base_url: str, model: str, timeout: float = DEFAULT_TIMEOUT_S,
                 client: httpx.Client | None = None) -> None:
        super().__init__(f"ollama/{model}", timeout, client)
        self._url = base_url.rstrip("/") + "/api/embed"
        self._model = model

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        data = self._post(self._url, {"model": self._model, "input": texts})
        vecs = data.get("embeddings") if isinstance(data, dict) else None
        if not isinstance(vecs, list):
            raise EmbeddingError(f"The embedding service ({self.name}) sent an unexpected reply.")
        return vecs


class OpenAICompatEmbedder(_RemoteEmbedder):
    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = DEFAULT_TIMEOUT_S,
                 client: httpx.Client | None = None) -> None:
        super().__init__(model, timeout, client)
        self._url = base_url.rstrip("/") + "/embeddings"
        self._model = model
        self._api_key = api_key

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        data = self._post(self._url, {"model": self._model, "input": texts}, headers)
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
            raise EmbeddingError(f"The embedding service ({self.name}) sent an unexpected reply.")
        items = sorted(items, key=lambda it: int(it.get("index", 0)))
        return [it.get("embedding") for it in items]  # type: ignore[misc]


def get_embedder(settings: Settings | None = None) -> Embedder:
    """Embedder for EMBED_PROVIDER / EMBED_MODEL (hash by default)."""
    s = settings or get_settings()
    provider = s.embed_provider
    if provider == "hash":
        return HashEmbedder(s.hash_embed_dim)
    if provider == "sentence_transformers":
        return SentenceTransformersEmbedder(s.embed_model)
    if provider == "ollama":
        return OllamaEmbedder(s.ollama_base_url, s.embed_model, timeout=s.llm_timeout_s)
    if provider == "openai_compat":
        if not s.openai_compat_base_url:
            raise EmbeddingError("EMBED_PROVIDER=openai_compat needs OPENAI_COMPAT_BASE_URL.")
        return OpenAICompatEmbedder(s.openai_compat_base_url, s.embed_model, s.openai_compat_api_key,
                                    timeout=s.llm_timeout_s)
    raise EmbeddingError(f"Unknown embedding provider '{provider}'.")
