from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.dependencies import require_permission
from backend.auth.rbac import Permission
from backend.globals import STORE
from backend.llm.errors import ERROR_MESSAGES, error_code
from backend.llm.sse import sse_response
from backend.schemas.insights import InsightsGeneratePayload
from backend.services.insight_service import generate_insights, stream_insights

LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])


def _known_product(product_id: str) -> None:
    products = STORE.products()
    if products.empty or product_id not in set(products["product_id"].astype(str)):
        raise HTTPException(status_code=404, detail="Product not found")


@router.post("/generate")
def insights_generate(
    payload: InsightsGeneratePayload,
    user=Depends(require_permission(Permission.GENERATE_INSIGHTS)),
):
    """AI insights for a product, written from its sales and stock figures."""
    _known_product(payload.product_id)
    try:
        return generate_insights(payload.product_id, user_id=user.id, language=payload.language)
    except Exception as exc:
        LOGGER.error("Insight generation failed for %s: %s", payload.product_id, exc)
        code = error_code(exc)
        raise HTTPException(status_code=503 if code == "unavailable" else 502, detail=ERROR_MESSAGES[code]) from exc


@router.post("/generate/stream")
def insights_generate_stream(
    payload: InsightsGeneratePayload,
    user=Depends(require_permission(Permission.GENERATE_INSIGHTS)),
):
    """The same insights as SSE events, so the text shows while it is written."""
    _known_product(payload.product_id)
    return sse_response(stream_insights(payload.product_id, user_id=user.id, language=payload.language))


# ---------------------------------------------------------------------------
# LLM Observability Endpoints
# ---------------------------------------------------------------------------
@router.get("/monitor/stats")
def llm_monitor_stats(user: dict = Depends(require_permission(Permission.VIEW_MLOPS))):
    """Return aggregated LLM call statistics per feature."""
    from backend.llm.monitor import llm_monitor

    return {
        "stats": llm_monitor.get_stats(),
        "total_calls": sum(s["calls"] for s in llm_monitor.get_stats().values()),
    }


@router.get("/monitor/recent")
def llm_monitor_recent(
    limit: int = 50,
    feature: str | None = None,
    user: dict = Depends(require_permission(Permission.VIEW_MLOPS)),
):
    """Return recent LLM call records."""
    from backend.llm.monitor import llm_monitor

    return {
        "records": llm_monitor.get_recent(limit=limit, feature=feature),
        "count": len(llm_monitor.get_recent(limit=limit, feature=feature)),
    }


@router.get("/monitor/cache")
def llm_cache_stats(user: dict = Depends(require_permission(Permission.VIEW_MLOPS))):
    """Return LLM response cache statistics."""
    from backend.llm.cache import get_cache, is_cache_enabled

    if not is_cache_enabled():
        return {"enabled": False, "message": "Cache disabled via LLM_CACHE_ENABLED=false"}
    cache = get_cache()
    return {"enabled": True, **cache.stats}
