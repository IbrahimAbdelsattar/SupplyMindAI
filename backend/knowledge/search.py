"""Semantic search over locally persisted embeddings."""

from __future__ import annotations

import logging
from typing import Any, Sequence

import numpy as np
from sqlalchemy import or_, select

from backend.db import AgentMemory, KnowledgeDocument, KnowledgeEmbedding
from backend.knowledge.client import is_knowledge_available, knowledge_session
from backend.knowledge.config import get_knowledge_settings
from backend.knowledge.embeddings import embed_text

LOGGER = logging.getLogger(__name__)


# What a caller means by a topic, in terms of the document types that are stored.
TOPICS: dict[str, tuple[str, ...]] = {
    "inventory": ("inventory", "incident", "recommendation"),
}
MAX_HIT_CHARS = 1500


def _similarities(query: list[float], stored: list[tuple[list[float] | None, dict | None]]) -> np.ndarray:
    """Cosine similarity of each stored (vector, metadata) with the query.

    0 for vectors another embedding model made: their numbers mean something else.
    """
    current = get_knowledge_settings().embedding_model
    vectors = [vector for vector, _ in stored]
    result = np.zeros(len(stored))
    usable = [
        i for i, (vector, metadata) in enumerate(stored)
        if vector and len(vector) == len(query) and (metadata or {}).get("model", current) == current
    ]
    if usable:
        matrix = np.asarray([vectors[i] for i in usable], dtype=float)
        target = np.asarray(query, dtype=float)
        norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(target)
        result[usable] = np.divide(matrix @ target, norms, out=np.zeros(len(usable)), where=norms > 0)
    return result


def _matching_text(chunks: list[tuple[float, int, str]]) -> str:
    """The best-matching passages of one document, in reading order."""
    chosen: list[tuple[int, str]] = []
    size = 0
    for _, index, text in sorted(chunks, key=lambda chunk: -chunk[0]):
        if chosen and size + len(text) > MAX_HIT_CHARS:
            break
        chosen.append((index, text))
        size += len(text)
    return "\n".join(text for _, text in sorted(chosen))


def semantic_search(
    query: str,
    *,
    source_type: str | Sequence[str] | None = None,
    product_id: str | None = None,
    user_id: str | None = None,
    match_count: int | None = None,
    match_threshold: float | None = None,
    metadata_filters: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Documents closest in meaning to the query, each with the passages that matched."""
    if not query.strip() or not is_knowledge_available():
        return []

    settings = get_knowledge_settings()
    if match_threshold is None:
        # Whatever is stored about the product asked for is on topic, however the question
        # is worded; vectors of another model score 0 and stay out.
        match_threshold = 0.01 if product_id else settings.match_threshold
    limit = match_count or settings.default_match_count

    try:
        statement = select(
            KnowledgeDocument.id,
            KnowledgeDocument.source_type,
            KnowledgeDocument.source_id,
            KnowledgeDocument.title,
            KnowledgeDocument.document_metadata,
            KnowledgeDocument.updated_at,
            KnowledgeEmbedding.embedding,
            KnowledgeEmbedding.embedding_metadata,
            KnowledgeEmbedding.chunk_index,
            KnowledgeEmbedding.chunk_content,
        ).join(KnowledgeEmbedding, KnowledgeEmbedding.document_id == KnowledgeDocument.id)
        if source_type:
            types = [source_type] if isinstance(source_type, str) else list(source_type)
            statement = statement.where(KnowledgeDocument.source_type.in_(types))
        # Without a user, only shared documents are visible. Private ones must
        # never leak because a caller forgot to say who is asking.
        visible = KnowledgeDocument.user_id.is_(None)
        if user_id:
            visible = or_(KnowledgeDocument.user_id == user_id, visible)
        statement = statement.where(visible)
        if product_id:
            statement = statement.where(
                or_(
                    KnowledgeDocument.source_id == product_id,
                    KnowledgeDocument.document_metadata["product_id"].as_string() == product_id,
                )
            )
        for key, value in (metadata_filters or {}).items():
            statement = statement.where(KnowledgeDocument.document_metadata[key].as_string() == str(value))
        with knowledge_session() as db:
            rows = db.execute(statement).all()
        if not rows:
            return []

        scores = _similarities(embed_text(query), [(row.embedding, row.embedding_metadata) for row in rows])
        documents: dict[str, Any] = {}
        matches: dict[str, list[tuple[float, int, str]]] = {}
        for row, score in zip(rows, scores):
            if score >= match_threshold:
                documents[row.id] = row
                matches.setdefault(row.id, []).append((float(score), row.chunk_index, row.chunk_content))

        hits = [
            {
                "document_id": row.id,
                "source_type": row.source_type,
                "source_id": row.source_id,
                "title": row.title,
                "content": _matching_text(matches[row.id]),
                "metadata": {k: v for k, v in (row.document_metadata or {}).items() if k != "fingerprint"},
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                "similarity": max(score for score, _, _ in matches[row.id]),
            }
            for row in documents.values()
        ]
        return sorted(hits, key=lambda hit: hit["similarity"], reverse=True)[:limit]
    except Exception as exc:
        LOGGER.warning("Semantic search failed: %s", exc)
        return []


def source_references(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the user is told about where an answer came from: never the text itself."""
    keys = ("document_id", "title", "source_type", "source_id", "updated_at", "similarity")
    return [{key: hit.get(key) for key in keys} for hit in hits]


def search_memory(
    query: str, *, agent_type: str | None = None, user_id: str | None = None, match_count: int = 5
) -> list[dict[str, Any]]:
    if not query.strip() or not is_knowledge_available():
        return []

    threshold = get_knowledge_settings().match_threshold
    try:
        with knowledge_session() as db:
            statement = select(AgentMemory).where(AgentMemory.embedding.is_not(None))
            if agent_type:
                statement = statement.where(AgentMemory.agent_type == agent_type)
            visible = AgentMemory.user_id.is_(None)
            if user_id:
                visible = or_(AgentMemory.user_id == user_id, visible)
            statement = statement.where(visible)
            memories = list(db.scalars(statement))

        if not memories:
            return []
        scores = _similarities(embed_text(query), [(memory.embedding, memory.memory_metadata) for memory in memories])
        results = []
        for memory, score in zip(memories, scores):
            similarity = float(score)
            if similarity >= threshold:
                results.append(
                    {
                        "memory_id": memory.id,
                        "agent_type": memory.agent_type,
                        "memory_key": memory.memory_key,
                        "content": memory.content,
                        "metadata": memory.memory_metadata or {},
                        "updated_at": memory.updated_at.isoformat() if memory.updated_at else None,
                        "similarity": similarity,
                    }
                )
        return sorted(results, key=lambda row: row["similarity"], reverse=True)[:match_count]
    except Exception as exc:
        LOGGER.warning("Memory search failed: %s", exc)
        return []
