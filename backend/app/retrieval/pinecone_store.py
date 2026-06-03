"""Pinecone-backed vector store for runbook + telemetry retrieval.

This module provides a thin async wrapper around the Pinecone client.
If Pinecone credentials are not configured, the store falls back to an
in-process cosine-similarity index over embeddings stored in memory,
which is sufficient for tests and local dev.
"""
from __future__ import annotations

import asyncio
import math
from collections import defaultdict
from typing import Any

import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class InMemoryVectorStore:
    """Cosine-similarity vector store with per-namespace partitioning.

    Used as a fallback when Pinecone is not configured. Suitable for
    tests and small-scale local development.
    """

    def __init__(self) -> None:
        self._vectors: dict[str, dict[str, list[float]]] = defaultdict(dict)
        self._metadata: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self._lock = asyncio.Lock()

    async def upsert(
        self,
        namespace: str,
        ids: list[str],
        embeddings: list[list[float]],
        metadata: list[dict[str, Any]] | None = None,
    ) -> None:
        metadata = metadata or [{} for _ in ids]
        async with self._lock:
            for id_, vec, meta in zip(ids, embeddings, metadata, strict=True):
                self._vectors[namespace][id_] = vec
                self._metadata[namespace][id_] = meta

    async def query(
        self,
        namespace: str,
        embedding: list[float],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        async with self._lock:
            ids = list(self._vectors.get(namespace, {}).keys())
            if not ids:
                return []
            scored = []
            for id_ in ids:
                vec = self._vectors[namespace][id_]
                score = _cosine_similarity(embedding, vec)
                scored.append((score, id_, self._metadata[namespace][id_]))
            scored.sort(key=lambda x: x[0], reverse=True)
            return [
                {"id": id_, "score": score, "metadata": meta}
                for score, id_, meta in scored[:top_k]
            ]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class PineconeStore:
    """Async wrapper around the Pinecone client.

    In production, configure `pinecone_api_key` + `pinecone_index` in env.
    The class transparently falls back to the in-memory store when keys
    are missing, which keeps local dev and tests zero-dependency.
    """

    def __init__(self) -> None:
        self._client: Any = None
        self._index: Any = None
        self._fallback = InMemoryVectorStore()
        self._use_pinecone = False
        self._init_pinecone()

    def _init_pinecone(self) -> None:
        if not settings.pinecone_api_key:
            logger.info("pinecone_disabled", reason="no API key configured")
            return
        try:
            from pinecone import Pinecone

            self._client = Pinecone(api_key=settings.pinecone_api_key)
            self._index = self._client.Index(settings.pinecone_index)
            self._use_pinecone = True
            logger.info("pinecone_enabled", index=settings.pinecone_index)
        except ImportError:
            logger.warning("pinecone_client_not_installed_using_fallback")

    async def upsert(
        self,
        namespace: str,
        ids: list[str],
        embeddings: list[list[float]],
        metadata: list[dict[str, Any]] | None = None,
    ) -> None:
        if self._use_pinecone and self._index is not None:
            meta = metadata or [{} for _ in ids]
            records = [
                {"id": id_, "values": vec, "metadata": m}
                for id_, vec, m in zip(ids, embeddings, meta, strict=True)
            ]
            await asyncio.to_thread(self._index.upsert, vectors=records, namespace=namespace)
        else:
            await self._fallback.upsert(namespace, ids, embeddings, metadata)

    async def query(
        self,
        namespace: str,
        embedding: list[float],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if self._use_pinecone and self._index is not None:
            result = await asyncio.to_thread(
                self._index.query,
                namespace=namespace,
                vector=embedding,
                top_k=top_k,
                include_metadata=True,
            )
            return [
                {
                    "id": m["id"],
                    "score": m["score"],
                    "metadata": m.get("metadata", {}),
                }
                for m in result.get("matches", [])
            ]
        return await self._fallback.query(namespace, embedding, top_k)


# Module-level singleton
_store: PineconeStore | None = None


def get_store() -> PineconeStore:
    global _store
    if _store is None:
        _store = PineconeStore()
    return _store
