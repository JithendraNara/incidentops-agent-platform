"""Seed the runbook + postmortem corpus into the vector store.

Reads Markdown files from `data/runbooks/`, chunks them by section,
embeds each chunk, and upserts into the `runbooks` namespace. Run once
on first startup or after adding new runbooks.
"""
from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import structlog

from app.retrieval.embeddings import get_embedder
from app.retrieval.pinecone_store import get_store

logger = structlog.get_logger()

NAMESPACE = "runbooks"


def _chunk_markdown(text: str) -> list[dict[str, str]]:
    """Split a Markdown document into section chunks.

    Each chunk carries its section title as metadata so retrieval can
    surface the right part of the runbook.
    """
    chunks: list[dict[str, str]] = []
    current_title = "intro"
    current_body: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if current_body:
                chunks.append({"title": current_title, "body": "\n".join(current_body).strip()})
            current_title = line[3:].strip()
            current_body = []
        else:
            current_body.append(line)
    if current_body:
        chunks.append({"title": current_title, "body": "\n".join(current_body).strip()})
    return [c for c in chunks if c["body"]]


async def seed_runbooks(corpus_dir: str | Path = "data/runbooks") -> int:
    """Seed runbooks from disk into the vector store.

    Returns the number of chunks ingested. Safe to call repeatedly —
    each chunk gets a stable UUID derived from its content.
    """
    corpus_path = Path(corpus_dir)
    if not corpus_path.exists():
        logger.warning("runbook_corpus_missing", path=str(corpus_path))
        return 0

    embedder = get_embedder()
    store = get_store()

    total = 0
    for runbook_path in sorted(corpus_path.glob("*.md")):
        text = runbook_path.read_text(encoding="utf-8")
        chunks = _chunk_markdown(text)
        if not chunks:
            continue

        ids = [str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{runbook_path.name}::{c['title']}"))
               for c in chunks]
        embeddings = await embedder.embed([c["body"] for c in chunks])
        metadata = [
            {
                "source": runbook_path.name,
                "title": c["title"],
                "body": c["body"],
            }
            for c in chunks
        ]
        await store.upsert(NAMESPACE, ids, embeddings, metadata)
        total += len(chunks)
        logger.info("runbook_ingested", file=runbook_path.name, chunks=len(chunks))

    return total


if __name__ == "__main__":
    count = asyncio.run(seed_runbooks())
    print(f"Seed complete: {count} chunks ingested.")
