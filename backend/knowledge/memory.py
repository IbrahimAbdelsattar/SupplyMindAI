"""Database-backed long-term agent memory."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select

from backend.db import AgentMemory
from backend.knowledge.client import is_knowledge_available, knowledge_session
from backend.knowledge.config import get_knowledge_settings
from backend.knowledge.embeddings import embed_text
from backend.knowledge.search import search_memory

LOGGER = logging.getLogger(__name__)


def upsert_memory(
    *, agent_type: str, memory_key: str, content: str, user_id: str | None = None,
    metadata: dict[str, Any] | None = None, with_embedding: bool = True,
) -> dict[str, Any] | None:
    if not is_knowledge_available():
        return None
    now = datetime.now(timezone.utc)
    metadata = {**(metadata or {}), "model": get_knowledge_settings().embedding_model}
    try:
        # Outside the session: the model may take a while, and a transaction should not wait.
        embedding = embed_text(content) if with_embedding else None
        with knowledge_session() as db:
            memory = db.scalar(
                select(AgentMemory).where(
                    AgentMemory.agent_type == agent_type,
                    AgentMemory.memory_key == memory_key,
                    AgentMemory.user_id == user_id,
                )
            )
            if memory is None:
                memory = AgentMemory(
                    id=str(uuid.uuid4()), user_id=user_id, agent_type=agent_type,
                    memory_key=memory_key, created_at=now, updated_at=now,
                )
                db.add(memory)
            memory.content = content
            memory.memory_metadata = metadata
            memory.embedding = embedding
            memory.updated_at = now
        return {
            "agent_type": agent_type, "memory_key": memory_key, "content": content,
            "user_id": user_id, "metadata": metadata, "updated_at": now.isoformat(),
        }
    except Exception as exc:
        LOGGER.warning("Memory upsert failed: %s", exc)
        return None


def prune_memories(*, agent_type: str, user_id: str, keep: int) -> None:
    """Drop this user's oldest memories of one agent beyond the newest `keep`."""
    if not is_knowledge_available():
        return
    mine = (AgentMemory.agent_type == agent_type, AgentMemory.user_id == user_id)
    try:
        with knowledge_session() as db:
            old = db.scalars(
                select(AgentMemory.id).where(*mine).order_by(AgentMemory.updated_at.desc()).offset(keep)
            ).all()
            if old:
                db.execute(delete(AgentMemory).where(AgentMemory.id.in_(old)))
    except Exception as exc:
        LOGGER.warning("Memory pruning failed: %s", exc)


def recall_memory(
    query: str, *, agent_type: str | None = None, user_id: str | None = None, limit: int = 5
) -> list[dict[str, Any]]:
    return search_memory(query, agent_type=agent_type, user_id=user_id, match_count=limit)
