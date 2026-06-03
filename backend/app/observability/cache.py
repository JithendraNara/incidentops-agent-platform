"""Async-safe LLM response cache.

In production, back this with Redis. In dev, falls back to an in-process
LRU dict so tests don't require external services.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections import OrderedDict
from typing import Any

from app.config import get_settings

settings = get_settings()


class AsyncTTLCache:
    """Small async-safe TTL cache.

    Used to short-circuit duplicate LLM calls within the same process.
    Production deployments should swap this for Redis.
    """

    def __init__(self, max_size: int = 1024, default_ttl_s: int = 300) -> None:
        self._data: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = asyncio.Lock()
        self._max_size = max_size
        self._default_ttl_s = default_ttl_s

    def _is_expired(self, expires_at: float) -> bool:
        return time.monotonic() > expires_at

    async def get(self, key: str) -> Any | None:
        async with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if self._is_expired(expires_at):
                self._data.pop(key, None)
                return None
            # Move to end for LRU
            self._data.move_to_end(key)
            return value

    async def set(self, key: str, value: Any, ttl_s: int | None = None) -> None:
        async with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = (
                time.monotonic() + (ttl_s or self._default_ttl_s),
                value,
            )
            if len(self._data) > self._max_size:
                self._data.popitem(last=False)

    async def clear(self) -> None:
        async with self._lock:
            self._data.clear()


# Module-level singleton
_cache: AsyncTTLCache | None = None


def get_cache() -> AsyncTTLCache:
    global _cache
    if _cache is None:
        _cache = AsyncTTLCache()
    return _cache


def make_key(prefix: str, payload: dict[str, Any]) -> str:
    """Stable cache key from a prefix + JSON-serializable payload."""
    serialized = json.dumps(payload, sort_keys=True, default=str)
    digest = hashlib.sha256(serialized.encode()).hexdigest()[:32]
    return f"{prefix}:{digest}"


async def cached_call(
    prefix: str,
    payload: dict[str, Any],
    producer,
    ttl_s: int | None = None,
) -> Any:
    """Execute producer() with caching by content hash.

    Useful for LLM calls whose prompt is fully determined by the input —
    a repeated incident with the same context will hit the cache.
    """
    cache = get_cache()
    key = make_key(prefix, payload)
    cached = await cache.get(key)
    if cached is not None:
        return cached
    value = await producer()
    await cache.set(key, value, ttl_s=ttl_s)
    return value
