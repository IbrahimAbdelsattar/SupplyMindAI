"""Inventory knowledge tool of the LangGraph agents."""

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.knowledge.rag import get_operational_snapshot
from backend.tools.knowledge_tools import search_inventory_knowledge


class InventoryQueryInput(BaseModel):
    query: str = Field(..., description="Question about stock levels, reorder, stockout, overstock, safety stock, EOQ or lead times.")
    product_id: str = Field(default="", description="Optional product ID to narrow down inventory context.")


@tool("query_inventory_knowledge", args_schema=InventoryQueryInput)
def query_inventory_knowledge(query: str, config: RunnableConfig, product_id: str = "") -> str:
    """Current stock position of the products, and what the knowledge base holds about them."""
    found = search_inventory_knowledge.invoke({"query": query, "product_id": product_id}, config=config)
    return f"{get_operational_snapshot(product_id or None)}\n\n{found}"
