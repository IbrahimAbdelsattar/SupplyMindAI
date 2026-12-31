"""SupplyMind Copilot — multi-source grounded assistant."""

from __future__ import annotations

from typing import Any


def copilot_chat(
    *,
    message: str,
    user_id: str,
    session_id: str | None = None,
    product_id: str | None = None,
    mode: str = "business",
) -> dict[str, Any]:
    from backend.ai.orchestrator.router import AIOrchestrator
    from backend.ai.orchestrator.session_manager import SessionManager

    session_id = SessionManager.get_or_create_session(session_id)
    result = AIOrchestrator().execute_query(
        query=message,
        user_id=user_id,
        session_id=session_id,
        product_id=product_id,
        mode=mode,
    )
    return {
        "answer": result.get("answer", ""),
        "sources": result.get("sources", []),
        "session_id": session_id,
        "grounded": result.get("grounded", False),
    }
