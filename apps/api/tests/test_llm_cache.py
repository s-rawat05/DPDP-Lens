"""Tests for app.llm.cache."""

from __future__ import annotations

import pytest

from app.llm.cache import LLMCache, MemoryCache, make_cache_key


def test_memory_cache_is_bounded_lru() -> None:
    cache = MemoryCache(max_items=2)
    assert isinstance(cache, LLMCache)
    cache.set("a", "1")
    cache.set("b", "2")
    assert cache.get("a") == "1"  # touch "a" so "b" becomes least recently used
    cache.set("c", "3")
    assert cache.get("b") is None
    assert cache.get("a") == "1" and cache.get("c") == "3"
    assert len(cache) == 2


def test_memory_cache_overwrite_and_validation() -> None:
    cache = MemoryCache(max_items=1)
    cache.set("k", "old")
    cache.set("k", "new")
    assert cache.get("k") == "new"
    with pytest.raises(ValueError):
        MemoryCache(max_items=0)


def test_cache_key_depends_on_every_part() -> None:
    base = {"llm_name": "anthropic/claude-opus-5-5", "prompt_version": "classify-v1",
            "schema_name": "LLMClassification", "structure_hash": "abc"}
    key = make_cache_key(**base)
    assert key == make_cache_key(**base)
    assert len(key) == 64
    for part in base:
        assert make_cache_key(**{**base, part: base[part] + "x"}) != key
