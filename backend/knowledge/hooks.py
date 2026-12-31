"""Keeps the knowledge base in step with the application, without slowing requests.

Every hook returns at once; one background thread does the work, in order, so two changes
to the same document cannot race. Set KNOWLEDGE_INDEXING=false to turn all of them off.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from backend.globals import STORE
from backend.knowledge.config import get_knowledge_settings

LOGGER = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="knowledge-index")
MAX_REPORT_ROWS = 50


def _run(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
    settings = get_knowledge_settings()
    if not settings.indexing_enabled:
        return

    def _task() -> None:
        try:
            fn(*args, **kwargs)
        except Exception as exc:
            LOGGER.warning("Background indexing failed in %s: %s", fn.__name__, exc)

    if not settings.ingestion_async:
        _task()
        return
    try:
        _executor.submit(_task)
    except RuntimeError as exc:  # the process is shutting down
        LOGGER.info("Indexing skipped: %s", exc)


def on_startup() -> None:
    from backend.knowledge.indexing import index_model, index_platform_and_inventory

    _run(index_platform_and_inventory)
    _run(index_model)


def on_data_reloaded() -> None:
    from backend.knowledge.indexing import index_inventory

    _run(index_inventory)


def on_stock_changed(product_id: str) -> None:
    from backend.knowledge.indexing import index_inventory

    _run(index_inventory, [product_id])


def on_model_ready() -> None:
    """A trained model was loaded or replaced: its forecasts are new."""
    from backend.knowledge.indexing import index_model

    _run(index_model)


def insight_text(result: dict[str, Any]) -> str:
    lines = [str(result.get("executive_summary", ""))]
    for insight in result.get("insights", []):
        lines.append(f"- {insight.get('title')}: {insight.get('description')}")
    if result.get("recommendations"):
        lines.append("Recommendations:")
        lines += [f"- {item}" for item in result["recommendations"]]
    return "\n".join(lines).strip()


def on_insight_generated(*, product_id: str, result: dict[str, Any], user_id: str) -> None:
    """Private to the user who asked for it: the text is an AI's opinion, not company data."""
    from backend.knowledge.ingestion import ingest_insight

    products = STORE.products()
    names = products.loc[products["product_id"].astype(str) == product_id, "product_name"]
    _run(
        ingest_insight,
        product_id=product_id,
        product_name=None if names.empty else str(names.iloc[0]),
        summary=insight_text(result),
        user_id=user_id,
    )


def on_report_generated(*, report_id: str, title: str, table: Any, user_id: str) -> None:
    """Private to the user who generated it: not every assistant user may open reports."""
    from backend.knowledge.ingestion import ingest_report

    rows = table.head(MAX_REPORT_ROWS).to_dict("records")
    content = "\n".join("; ".join(f"{column}: {value}" for column, value in row.items()) for row in rows)
    if len(table) > MAX_REPORT_ROWS:
        content += f"\nThe report has {len(table)} rows; the first {MAX_REPORT_ROWS} are listed here."
    _run(ingest_report, report_id=report_id, title=title, content=content, user_id=user_id)
