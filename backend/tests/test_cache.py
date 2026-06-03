"""Tests for the observability layer (cache + batcher)."""
from __future__ import annotations

import asyncio

import pytest

from app.observability.batching import AsyncBatcher
from app.observability.cache import AsyncTTLCache, cached_call, make_key


@pytest.mark.asyncio
async def test_cache_set_and_get() -> None:
    cache = AsyncTTLCache()
    await cache.set("k", {"v": 1})
    assert await cache.get("k") == {"v": 1}


@pytest.mark.asyncio
async def test_cache_ttl_expiry() -> None:
    cache = AsyncTTLCache(default_ttl_s=0)
    await cache.set("k", {"v": 1}, ttl_s=0)
    await asyncio.sleep(0.01)
    assert await cache.get("k") is None


@pytest.mark.asyncio
async def test_cached_call_short_circuits() -> None:
    calls = 0

    async def producer() -> int:
        nonlocal calls
        calls += 1
        return 42

    a = await cached_call("ns", {"x": 1}, producer)
    b = await cached_call("ns", {"x": 1}, producer)
    assert a == b == 42
    assert calls == 1


def test_make_key_is_stable() -> None:
    k1 = make_key("ns", {"a": 1, "b": 2})
    k2 = make_key("ns", {"b": 2, "a": 1})
    assert k1 == k2  # sort_keys=True makes it order-independent


@pytest.mark.asyncio
async def test_batcher_coalesces() -> None:
    received: list[list[int]] = []

    async def flush(payloads: list[int]) -> list[int]:
        received.append(payloads)
        return [p * 2 for p in payloads]

    batcher = AsyncBatcher(flush=flush, window_ms=10, max_batch=10)
    results = await asyncio.gather(*[batcher.submit(i) for i in range(5)])
    assert sorted(results) == [0, 2, 4, 6, 8]
    assert sum(len(b) for b in received) == 5
