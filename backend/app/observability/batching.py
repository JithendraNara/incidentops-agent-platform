"""Request batcher for high-throughput LLM calls.

Coalesces multiple LLM requests arriving within a short window into a
single batched call, reducing per-token overhead and improving
provider-side throughput. The batcher is transparent — callers submit
requests via `submit()` and get a future back.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

import structlog

logger = structlog.get_logger()


@dataclass
class _PendingRequest:
    payload: Any
    future: asyncio.Future[Any]
    submitted_at: float


class AsyncBatcher:
    """Collects requests for up to `window_ms` then flushes them as one batch."""

    def __init__(
        self,
        flush: Callable[[list[Any]], Awaitable[list[Any]]],
        window_ms: int = 50,
        max_batch: int = 32,
    ) -> None:
        self._flush = flush
        self._window_ms = window_ms
        self._max_batch = max_batch
        self._pending: list[_PendingRequest] = []
        self._lock = asyncio.Lock()
        self._timer_task: asyncio.Task[None] | None = None

    async def submit(self, payload: Any) -> Any:
        """Submit a request and return its result once the batch flushes."""
        future: asyncio.Future[Any] = asyncio.get_event_loop().create_future()
        req = _PendingRequest(payload=payload, future=future, submitted_at=time.monotonic())

        async with self._lock:
            self._pending.append(req)
            should_flush_now = len(self._pending) >= self._max_batch
            if self._timer_task is None or self._timer_task.done():
                self._timer_task = asyncio.create_task(self._delayed_flush())

        if should_flush_now:
            await self._flush_now()

        return await future

    async def _delayed_flush(self) -> None:
        await asyncio.sleep(self._window_ms / 1000.0)
        await self._flush_now()

    async def _flush_now(self) -> None:
        async with self._lock:
            if not self._pending:
                return
            batch = self._pending
            self._pending = []

        payloads = [r.payload for r in batch]
        try:
            results = await self._flush(payloads)
        except Exception as exc:  # noqa: BLE001
            logger.error("batcher_flush_failed", error=str(exc))
            for r in batch:
                if not r.future.done():
                    r.future.set_exception(exc)
            return

        if len(results) != len(batch):
            err = RuntimeError(
                f"Batcher flush returned {len(results)} results for {len(batch)} requests"
            )
            for r in batch:
                if not r.future.done():
                    r.future.set_exception(err)
            return

        for r, result in zip(batch, results, strict=True):
            if not r.future.done():
                r.future.set_result(result)


# Module-level singleton; configured lazily by callers
_batcher: AsyncBatcher | None = None


def configure_batcher(
    flush: Callable[[list[Any]], Awaitable[list[Any]]],
    window_ms: int = 50,
    max_batch: int = 32,
) -> AsyncBatcher:
    global _batcher
    _batcher = AsyncBatcher(flush=flush, window_ms=window_ms, max_batch=max_batch)
    return _batcher


def get_batcher() -> AsyncBatcher:
    if _batcher is None:
        raise RuntimeError("Batcher not configured. Call configure_batcher() at startup.")
    return _batcher
