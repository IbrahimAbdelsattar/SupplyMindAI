"""LangGraph tools for database-backed knowledge retrieval."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.knowledge.memory import recall_memory
from backend.knowledge.search import semantic_search


class KnowledgeSearchInput(BaseModel):
    query: str = Field(..., description="Semantic search query")
    product_id: str = Field(default="", description="Optional product filter")
    source_type: str = Field(default="", description="Optional: narrow the search within this tool's scope")


def _user_id(config: RunnableConfig | None) -> str | None:
    """The authenticated user, set by the agent. Not an argument the LLM can choose."""
    return ((config or {}).get("configurable") or {}).get("user_id")


def _scoped(requested: str, *allowed: str) -> str:
    """Keep the LLM-supplied source_type inside this tool's scope (first is default)."""
    return requested if requested in allowed else allowed[0]


def _format_hits(hits: list) -> str:
    if not hits:
        return "No matching knowledge found in the knowledge database."
    lines = []
    for h in hits:
        lines.append(
            f"- [{h.get('source_type')}] {h.get('title')} "
            f"(sim={h.get('similarity', 0):.2f}): {str(h.get('content', ''))[:600]}"
        )
    return "Retrieved knowledge:\n" + "\n".join(lines)


@tool("search_forecast_knowledge", args_schema=KnowledgeSearchInput)
def search_forecast_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve historical forecasts and forecast summaries."""
    hits = semantic_search(
        query,
        source_type=_scoped(source_type, "forecast"),
        product_id=product_id or None,
        user_id=_user_id(config),
        match_count=6,
    )
    return _format_hits(hits)


@tool("search_inventory_knowledge", args_schema=KnowledgeSearchInput)
def search_inventory_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve similar inventory incidents and recommendations."""
    hits = semantic_search(
        query,
        source_type=_scoped(source_type, "inventory", "inventory_intelligence", "incident", "recommendation"),
        product_id=product_id or None,
        user_id=_user_id(config),
        match_count=6,
    )
    if not hits:
        hits = semantic_search(
            query, source_type="incident", product_id=product_id or None, user_id=_user_id(config), match_count=4
        )
    return _format_hits(hits)


@tool("search_insights_knowledge", args_schema=KnowledgeSearchInput)
def search_insights_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve previous AI explanations and insights."""
    hits = semantic_search(
        query,
        source_type=_scoped(source_type, "insight", "report"),
        product_id=product_id or None,
        user_id=_user_id(config),
        match_count=6,
    )
    return _format_hits(hits)


@tool("search_mlops_knowledge", args_schema=KnowledgeSearchInput)
def search_mlops_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve drift and retraining history from knowledge base."""
    hits = semantic_search(
        query,
        source_type=_scoped(source_type, "mlops"),
        product_id=product_id or None,
        user_id=_user_id(config),
        match_count=6,
    )
    return _format_hits(hits)


@tool("recall_agent_memory", args_schema=KnowledgeSearchInput)
def recall_agent_memory_tool(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Recall long-term agent memory relevant to the query."""
    agent = _scoped(source_type, "copilot", "forecast", "inventory", "insights", "mlops")
    mem = recall_memory(query, agent_type=agent, user_id=_user_id(config))
    if not mem:
        return "No agent memory matches."
    return "Agent memory:\n" + "\n".join(f"- {m.get('content', '')[:400]}" for m in mem)
