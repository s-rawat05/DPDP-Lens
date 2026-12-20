"""Token-bucket rate limiting per client IP + route.

Used for login, signup, ask and every public /p/* POST. In-memory by default (one API process);
when Redis is configured and reachable (JOBS_MODE=rq) a per-minute window in Redis is shared
across API processes. A friendly 429 is raised when the bucket is empty.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request

from app.core.config import get_settings

log = logging.getLogger(__name__)
TOO_MANY = "Too many requests from your connection. Please wait a minute and try again."


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    """capacity tokens per minute, refilled continuously."""

    def __init__(self, per_min: int, *, redis_url: str | None = None) -> None:
        self.capacity = max(1, int(per_min))
        self.rate = self.capacity / 60.0
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()
        self._redis = None
        if redis_url:
            try:
                import redis

                client = redis.Redis.from_url(redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)
                client.ping()
                self._redis = client
            except Exception:  # noqa: BLE001 - fall back to memory
                self._redis = None

    def hit(self, key: str) -> bool:
        """Consume one token. Returns False when the caller is over the limit."""
        if self._redis is not None:
            try:
                window = int(time.time() // 60)
                rkey = f"dpdp:rl:{key}:{window}"
                count = int(self._redis.incr(rkey))
                if count == 1:
                    self._redis.expire(rkey, 70)
                return count <= self.capacity
            except Exception:  # noqa: BLE001 - Redis hiccup: use memory
                log.warning("Rate limiter: Redis unavailable, using in-memory buckets")
                self._redis = None
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=float(self.capacity), updated=now)
                self._buckets[key] = bucket
            bucket.tokens = min(self.capacity, bucket.tokens + (now - bucket.updated) * self.rate)
            bucket.updated = now
            if len(self._buckets) > 10_000:
                self._evict(now)
            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return True
            return False

    def _evict(self, now: float) -> None:
        full_after = 60.0
        for k in [k for k, b in self._buckets.items() if now - b.updated > full_after]:
            del self._buckets[k]

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def client_ip(request: Request) -> str:
    # Behind a proxy run uvicorn with --proxy-headers so request.client is the real client.
    return request.client.host if request.client else "unknown"


def build_limiter() -> RateLimiter:
    s = get_settings()
    return RateLimiter(s.public_rate_limit_per_min, redis_url=s.redis_url if s.jobs_mode == "rq" else None)


def rate_limit(route_key: str):  # type: ignore[no-untyped-def]
    """FastAPI dependency factory: rate_limit("login")."""

    def _dep(request: Request) -> None:
        limiter: RateLimiter | None = getattr(request.app.state, "rate_limiter", None)
        if limiter is None:
            limiter = build_limiter()
            request.app.state.rate_limiter = limiter
        if not limiter.hit(f"{route_key}:{client_ip(request)}"):
            raise HTTPException(status_code=429, detail=TOO_MANY)

    return _dep
