"""Document ingestion into the application knowledge database."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select

from backend.db import KnowledgeDocument, KnowledgeEmbedding
from backend.knowledge.client import is_knowledge_available, knowledge_session
from backend.knowledge.config import get_knowledge_settings
from backend.knowledge.embeddings import chunk_text, embed_texts_batch

LOGGER = logging.getLogger(__name__)
SourceType = str


def _fingerprint(title: str, content: str) -> str:
    """Changes when the text, or the model that turned it into vectors, changes."""
    raw = "\0".join((get_knowledge_settings().embedding_model, title, content))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ingest_document(
    *,
    title: str,
    content: str,
    source_type: SourceType,
    source_id: str | None = None,
    user_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Store a document and its vectors; returns None when that was not possible.

    A document with a `source_id` replaces the earlier version its owner stored under the
    same type and id, so a search never finds last week's stock level next to today's.
    """
    if not is_knowledge_available():
        return None

    now = datetime.now(timezone.utc)
    fingerprint = _fingerprint(title, content)
    meta = {**(metadata or {}), "ingested_at": now.isoformat(), "fingerprint": fingerprint}
    result = {"source_type": source_type, "source_id": source_id}

    same_document = (
        KnowledgeDocument.source_type == source_type,
        KnowledgeDocument.source_id == source_id,
        KnowledgeDocument.user_id.is_(None) if user_id is None else KnowledgeDocument.user_id == user_id,
    )
    try:
        if source_id is not None:
            with knowledge_session() as db:
                stored = db.scalars(select(KnowledgeDocument).where(*same_document)).all()
                if len(stored) == 1 and (stored[0].document_metadata or {}).get("fingerprint") == fingerprint:
                    stored[0].document_metadata = meta
                    stored[0].updated_at = now
                    return {**result, "document_id": stored[0].id, "chunks": 0, "unchanged": True}

        chunks = chunk_text(content) or [title]
        # The title names the product or page; later chunks would lose it otherwise.
        vectors = embed_texts_batch([f"{title}\n{chunk}" for chunk in chunks])

        document_id = str(uuid.uuid4())
        with knowledge_session() as db:
            if source_id is not None:
                old = db.scalars(select(KnowledgeDocument.id).where(*same_document)).all()
                if old:
                    db.execute(delete(KnowledgeEmbedding).where(KnowledgeEmbedding.document_id.in_(old)))
                    db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.id.in_(old)))
            db.add(
                KnowledgeDocument(
                    id=document_id,
                    user_id=user_id,
                    source_type=source_type,
                    source_id=source_id,
                    title=title,
                    content=content,
                    document_metadata=meta,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.flush()
            db.add_all(
                KnowledgeEmbedding(
                    id=str(uuid.uuid4()),
                    document_id=document_id,
                    embedding=vector,
                    chunk_index=index,
                    chunk_content=chunk,
                    embedding_metadata={"model": get_knowledge_settings().embedding_model},
                    created_at=now,
                )
                for index, (chunk, vector) in enumerate(zip(chunks, vectors))
            )
    except Exception as exc:
        LOGGER.warning("Could not index %s/%s: %s", source_type, source_id, exc)
        return None

    return {**result, "document_id": document_id, "chunks": len(chunks), "unchanged": False}


def delete_documents(document_ids: list[str]) -> None:
    if not document_ids:
        return
    with knowledge_session() as db:
        db.execute(delete(KnowledgeEmbedding).where(KnowledgeEmbedding.document_id.in_(document_ids)))
        db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.id.in_(document_ids)))


def ingest_insight(
    *, product_id: str, summary: str, user_id: str | None = None, product_name: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    return ingest_document(
        title=f"AI insight: {product_name or product_id} ({product_id})", content=summary, source_type="insight",
        source_id=product_id, user_id=user_id,
        metadata={"product_id": product_id, **(extra or {})},
    )


def ingest_report(
    *, report_id: str, title: str, content: str, user_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    return ingest_document(
        title=title, content=content, source_type="report", source_id=report_id,
        user_id=user_id, metadata=extra or {},
    )
