import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import select

from backend.db import Conversation
from backend.knowledge.client import is_knowledge_available, knowledge_session

LOGGER = logging.getLogger(__name__)


class ConversationManager:
    """Saves and retrieves conversation turns isolated by session, user, and agent type."""

    @staticmethod
    def save_exchange(
        *,
        user_id: str,
        session_id: str,
        agent_type: str,
        question: str,
        answer: str,
        sources: List[Dict[str, Any]] | None = None,
    ) -> None:
        """Store a question and its answer together, so history never holds half of one."""
        if not is_knowledge_available():
            return

        asked_at = datetime.now(timezone.utc)
        turns = (
            ("user", question, asked_at, {"agent_type": agent_type}),
            # A moment later, so that ordering by time keeps the question first.
            ("assistant", answer, asked_at + timedelta(milliseconds=1), {"agent_type": agent_type, "sources": sources or []}),
        )
        try:
            with knowledge_session() as db:
                db.add_all(
                    Conversation(
                        id=str(uuid.uuid4()),
                        user_id=user_id,
                        session_id=session_id,
                        role=role,
                        content=content,
                        conversation_metadata=metadata,
                        created_at=created_at,
                    )
                    for role, content, created_at, metadata in turns
                )
        except Exception as exc:
            LOGGER.warning("Failed to save conversation for agent %s: %s", agent_type, exc)

    @staticmethod
    def get_history(
        user_id: str,
        session_id: str,
        agent_type: str,
        limit: int = 10
    ) -> List[BaseMessage]:
        """Load recent conversation history strictly scoped to the active agent."""
        if not is_knowledge_available():
            return []

        try:
            with knowledge_session() as db:
                latest = (
                    select(Conversation.id)
                    .where(
                        Conversation.user_id == user_id,
                        Conversation.session_id == session_id,
                        Conversation.conversation_metadata["agent_type"].as_string() == agent_type,
                    )
                    .order_by(Conversation.created_at.desc())
                    .limit(limit)
                    .scalar_subquery()
                )
                rows = db.scalars(
                    select(Conversation).where(Conversation.id.in_(latest)).order_by(Conversation.created_at.asc())
                ).all()

            messages: List[BaseMessage] = []
            for turn in rows:
                if (turn.conversation_metadata or {}).get("agent_type") != agent_type:
                    continue
                if turn.role == "user":
                    messages.append(HumanMessage(content=turn.content))
                elif turn.role == "assistant" and messages:
                    # An answer without its question (stored by older versions) would only
                    # confuse the model, and some providers reject a history that starts so.
                    messages.append(AIMessage(content=turn.content))
            return messages
        except Exception as exc:
            LOGGER.warning("Failed to retrieve conversation history for agent %s: %s", agent_type, exc)
            return []
