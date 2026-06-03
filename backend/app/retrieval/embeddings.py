"""Embedding client used by the retrieval layer.

Supports OpenAI's text-embedding-3 family in production. Falls back to a
deterministic hash-based embedder for tests and offline dev so we never
require a live API key to ingest or query the local runbook corpus.
"""
from __future__ import annotations

import hashlib
import math
from typing import Any

import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()

_EMBED_DIM = 1536


class EmbeddingClient:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or settings.embedding_model
        self._openai: Any = None
        self._init_openai()

    def _init_openai(self) -> None:
        if not settings.openai_api_key:
            logger.info("openai_embeddings_disabled", reason="no API key")
            return
        try:
            from openai import AsyncOpenAI

            self._openai = AsyncOpenAI(api_key=settings.openai_api_key)
        except ImportError:
            logger.warning("openai_package_not_installed")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self._openai is not None:
            response = await self._openai.embeddings.create(model=self.model, input=texts)
            return [item.embedding for item in response.data]
        # Fallback: deterministic pseudo-embeddings for offline mode
        return [_hash_embed(t, _EMBED_DIM) for t in texts]

    async def embed_one(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0]


def _hash_embed(text: str, dim: int) -> list[float]:
    """Deterministic, normalized embedding for offline use.

    Splits the text into tokens, hashes each, and maps them into a
    fixed-dim vector. Cosine-similarity between similar phrases will
    be high enough to be useful for local tests, but this is NOT a
    real semantic embedding — wire up OpenAI/Anthropic in production.
    """
    vec = [0.0] * dim
    tokens = (text or "").lower().split()
    for token in tokens:
        digest = hashlib.sha256(token.encode()).digest()
        for i in range(0, len(digest), 4):
            chunk = int.from_bytes(digest[i : i + 4], "big")
            idx = chunk % dim
            sign = 1.0 if (chunk & 1) else -1.0
            vec[idx] += sign
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


# Module-level singleton
_client: EmbeddingClient | None = None


def get_embedder() -> EmbeddingClient:
    global _client
    if _client is None:
        _client = EmbeddingClient()
    return _client
