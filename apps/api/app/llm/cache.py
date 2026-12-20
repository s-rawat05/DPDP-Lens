"""Cache for validated LLM answers, keyed by form structure.

The same form structure + model + prompt version always gets the same labels, so re-scans of an
unchanged form cost nothing. The api owner provides a DB-backed cache with the same protocol.
Values are JSON strings of already-validated Pydantic objects; callers re-validate on read.
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMCache(Protocol):
    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str) -> None: ...


def make_cache_key(*, llm_name: str, prompt_version: str, schema_name: str, structure_hash: str) -> str:
    """sha256 of provider/model + prompt version + schema name + the form's structure hash."""
    blob = "\x1f".join([llm_name, prompt_version, schema_name, structure_hash])
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class MemoryCache:
    """Thread-safe, bounded LRU cache kept in process memory."""

    def __init__(self, max_items: int = 256) -> None:
        if max_items < 1:
            raise ValueError("max_items must be at least 1")
        self._max = max_items
        self._data: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            value = self._data.get(key)
            if value is not None:
                self._data.move_to_end(key)
            return value

    def set(self, key: str, value: str) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)
