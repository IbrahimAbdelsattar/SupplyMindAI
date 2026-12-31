"""LangGraph tools for database-backed knowledge retrieval."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.knowledge.memory import recall_memory
from backend.knowledge.search import TOPICS, semantic_search


class KnowledgeSearchInput(BaseModel):
    query: str = Field(..., description="Semantic search query")
    product_id: str = Field(default="", description="Optional product filter")
    source_type: str = Field(default="", description="Optional: narrow the search within this tool's scope")


def _user_id(config: RunnableConfig | None) -> str | None:
    """The authenticated user, set by the agent. Not an argument the LLM can choose."""
    return ((config or {}).get("configurable") or {}).get("user_id")


def _search(query: str, config: RunnableConfig | None, product_id: str, requested: str, *allowed: str) -> str:
    """Search the document types this tool may read; the LLM can narrow them, not widen them."""
    hits = semantic_search(
        query,
        source_type=requested if requested in allowed else allowed,
        product_id=product_id or None,
        user_id=_user_id(config),
        match_count=6,
    )
    if not hits:
        return "No matching knowledge found."
    return "Retrieved knowledge:\n" + "\n\n".join(
        f"[{hit['source_type']}] {hit['title']} (updated {str(hit['updated_at'])[:10]})\n{hit['content']}" for hit in hits
    )


@tool("search_forecast_knowledge", args_schema=KnowledgeSearchInput)
def search_forecast_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve the current monthly demand forecasts per product, with their measured accuracy."""
    return _search(query, config, product_id, source_type, "forecast")


@tool("search_inventory_knowledge", args_schema=KnowledgeSearchInput)
def search_inventory_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve stock profiles, past inventory incidents and recommendations."""
    return _search(query, config, product_id, source_type, *TOPICS["inventory"])


@tool("search_insights_knowledge", args_schema=KnowledgeSearchInput)
def search_insights_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve AI insights and reports this user generated earlier."""
    return _search(query, config, product_id, source_type, "insight", "report")


@tool("search_mlops_knowledge", args_schema=KnowledgeSearchInput)
def search_mlops_knowledge(
    query: str, config: RunnableConfig, product_id: str = "", source_type: str = ""
) -> str:
    """Retrieve model accuracy, drift and training history from the knowledge base."""
    return _search(query, config, product_id, source_type, "mlops")


class MemoryInput(BaseModel):
    query: str = Field(..., description="What to look for in earlier conversations")


@tool("recall_agent_memory", args_schema=MemoryInput)
def recall_agent_memory_tool(query: str, config: RunnableConfig) -> str:
    """Recall what this user asked before and what the answer was. Figures may be out of date."""
    agent = ((config or {}).get("configurable") or {}).get("agent_type") or "copilot"
    memories = recall_memory(query, agent_type=agent, user_id=_user_id(config))
    if not memories:
        return "No agent memory matches."
    return "Agent memory:\n" + "\n".join(f"- ({str(m['updated_at'])[:10]}) {m['content']}" for m in memories)
