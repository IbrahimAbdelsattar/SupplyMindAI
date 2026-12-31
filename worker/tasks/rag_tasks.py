from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from celery import shared_task
from sqlalchemy.orm import Session

from backend.db import Conversation, KnowledgeDocument, SessionLocal
from backend.knowledge.ingestion import delete_documents, ingest_document

LOGGER = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3, default_retry_delay=30, queue="rag")
def index_knowledge_document(
    self,
    tenant_id: str,
    doc_id: str,
    content: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    LOGGER.info("Indexing document %s for tenant=%s", doc_id, tenant_id)
    try:
        res = ingest_document(
            title=f"Doc {doc_id}",
            content=content or "",
            source_type="general",
            source_id=doc_id,
            user_id=tenant_id,
            metadata=metadata or {},
        )
        if not res:
            LOGGER.warning("Document %s skipped (knowledge unavailable)", doc_id)
            return {"tenant_id": tenant_id, "doc_id": doc_id, "status": "skipped"}
        LOGGER.info("Document %s indexed successfully", doc_id)
        return {"tenant_id": tenant_id, "doc_id": doc_id, "status": "indexed"}
    except Exception as exc:
        LOGGER.error("Failed to index document %s: %s", doc_id, exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, queue="rag")
def reindex_collection(
    self,
    tenant_id: str,
) -> dict[str, Any]:
    LOGGER.info("Reindexing collection for tenant=%s", tenant_id)
    db: Session = SessionLocal()
    try:
        convs = (
            db.query(Conversation)
            .filter(Conversation.user_id == tenant_id, Conversation.session_id.isnot(None))
            .order_by(Conversation.session_id, Conversation.created_at)
            .all()
        )
        sessions: dict[str, list[str]] = {}
        for c in convs:
            sessions.setdefault(c.session_id, []).append(f"{c.role}: {c.content}")

        count = 0
        for session_id, messages in sessions.items():
            stored = ingest_document(
                title="Earlier conversation",
                content="\n".join(messages),
                source_type="conversation",
                source_id=session_id,
                user_id=tenant_id,
                metadata={
                    "session_id": session_id,
                    "conversation_count": len(messages),
                },
            )
            count += stored is not None

        # Conversations that were deleted since the last run.
        indexed = db.query(KnowledgeDocument.id, KnowledgeDocument.source_id).filter(
            KnowledgeDocument.user_id == tenant_id,
            KnowledgeDocument.source_type == "conversation",
        )
        delete_documents([row.id for row in indexed if row.source_id not in sessions])
        LOGGER.info("Reindex complete for tenant=%s — %d sessions", tenant_id, count)
        return {"tenant_id": tenant_id, "sessions_indexed": count}
    except Exception as exc:
        LOGGER.error("Reindex failed for tenant=%s: %s", tenant_id, exc)
        raise self.retry(exc=exc)
    finally:
        db.close()


@shared_task(queue="rag")
def warm_up_rag() -> dict[str, Any]:
    """Bring the shared knowledge up to date with the data files; runs every night."""
    from backend.globals import STORE
    from backend.knowledge.indexing import index_model, index_platform_and_inventory

    STORE._cache.clear()
    return {"status": "refreshed", "platform_and_inventory": index_platform_and_inventory(), "model": index_model()}
