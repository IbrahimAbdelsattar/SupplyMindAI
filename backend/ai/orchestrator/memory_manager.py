import hashlib
import logging

from backend.knowledge.memory import prune_memories, recall_memory, upsert_memory

LOGGER = logging.getLogger(__name__)

MAX_MEMORIES_PER_USER = 200


class MemoryManager:
    """Manages isolated agent memory scopes using the AgentMemory table."""

    @staticmethod
    def get_context(agent_type: str, query: str, user_id: str, session_id: str = "", limit: int = 3) -> str:
        """Similar questions this user asked the same agent before, with the answers given."""
        # Memories of the current session are in the conversation history already.
        memories = [
            memory
            for memory in recall_memory(query=query, agent_type=agent_type, user_id=user_id, limit=limit + 10)
            if not (session_id and memory["memory_key"].startswith(f"session:{session_id}:"))
        ]
        return "\n".join(f"- ({str(m['updated_at'])[:10]}) {m['content']}" for m in memories[:limit])

    @staticmethod
    def save_memory(agent_type: str, session_id: str, user_id: str, question: str, answer: str) -> None:
        """Remember an answered question. Asking the same thing again replaces it."""
        digest = hashlib.sha256(question.strip().lower().encode("utf-8")).hexdigest()[:16]
        upsert_memory(
            agent_type=agent_type,
            memory_key=f"session:{session_id}:{digest}",
            content=f"Q: {question[:300]}\nA: {answer[:400]}",
            user_id=user_id,
        )
        prune_memories(agent_type=agent_type, user_id=user_id, keep=MAX_MEMORIES_PER_USER)
