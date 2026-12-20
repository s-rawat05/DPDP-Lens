"""DbLLMCache: the llm_cache table as an implementation of app.llm.cache.LLMCache (get/set).

Keys are opaque cache keys built by the LLM client (e.g. a hash of the form structure + prompt
version); values are the model's JSON/text output. Prompts and form text are never stored here.
Each call uses its own short session so the cache is safe to use from job threads.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import LLMCacheRow
from app.db.session import get_session_factory

log = logging.getLogger(__name__)


class DbLLMCache:
    def __init__(self, session_factory: sessionmaker[Session] | None = None) -> None:
        self._factory = session_factory

    def _session(self) -> Session:
        return (self._factory or get_session_factory())()

    def get(self, key: str) -> str | None:
        try:
            with self._session() as s:
                return s.execute(select(LLMCacheRow.value).where(LLMCacheRow.key == key)).scalar_one_or_none()
        except Exception as exc:  # noqa: BLE001 - a cache miss is always safe
            log.warning("LLM cache read failed (%s)", type(exc).__name__)
            return None

    def set(self, key: str, value: Any) -> None:
        if not isinstance(value, str):
            value = value.model_dump_json() if hasattr(value, "model_dump_json") else json.dumps(value)
        try:
            with self._session() as s:
                stmt = insert(LLMCacheRow).values(key=key, value=value)
                s.execute(stmt.on_conflict_do_update(index_elements=["key"], set_={"value": value}))
                s.commit()
        except Exception as exc:  # noqa: BLE001 - caching is best effort
            log.warning("LLM cache write failed (%s)", type(exc).__name__)

    def delete(self, key: str) -> None:
        with self._session() as s:
            s.execute(delete(LLMCacheRow).where(LLMCacheRow.key == key))
            s.commit()
