"""Runbook retrieval tool, used by agents for retrieval-augmented reasoning.

Wraps the Pinecone vector store with a stable interface agents can
call to find relevant runbook sections for a given question.
"""
from __future__ import annotations

from typing import Any

from app.retrieval.embeddings import get_embedder
from app.retrieval.pinecone_store import get_store

NAMESPACE = "runbooks"


async def search_runbook(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Find the `top_k` most relevant runbook sections for `query`."""
    embedder = get_embedder()
    store = get_store()
    embedding = await embedder.embed_one(query)
    results = await store.query(NAMESPACE, embedding, top_k=top_k)
    return [
        {
            "source": r["metadata"].get("source", "unknown"),
            "title": r["metadata"].get("title", "untitled"),
            "body": r["metadata"].get("body", ""),
            "score": r["score"],
        }
        for r in results
    ]
