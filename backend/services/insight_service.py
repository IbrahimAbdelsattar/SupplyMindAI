from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncGenerator

import pandas as pd
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from backend.analytics import daily_demand, daily_demand_stats, load_model_metrics, reorder_plan
from backend.globals import STORE, load_ml_model
from backend.knowledge import hooks
from backend.knowledge.langsmith_tracing import configure_langsmith
from backend.llm.executive_prompts import SUPPLY_CHAIN_INSIGHTS_PROMPT
from backend.llm.limits import get_input_budget, truncate_to_budget
from backend.llm.structured import complete_json, language_rule, stream_json

configure_langsmith()

try:
    from langsmith import traceable as _traceable
except ImportError:
    def _traceable(*a, **kw):  # type: ignore
        def deco(fn):
            return fn
        return deco

LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Statistical context from CSVs (fast, no ML model needed)
# ---------------------------------------------------------------------------
def _build_statistical_context(product_id: str) -> dict[str, Any]:
    sales = STORE.sales_daily()
    products = STORE.products()

    match = products[products["product_id"] == product_id] if not products.empty else products
    product = match.iloc[0].to_dict() if not match.empty else {}
    unit_price = product.get("unit_price")
    if unit_price is None or pd.isna(unit_price):
        prices = [product.get(k) for k in ("min_price", "max_price")]
        prices = [float(v) for v in prices if v is not None and not pd.isna(v)]
        unit_price = sum(prices) / len(prices) if prices else 0.0

    # Units per calendar day over the last 90 days of data, with zeros for quiet days.
    demand = daily_demand(sales, 90)
    days = demand[product_id] if product_id in demand.columns else pd.Series([0.0] * 90)
    last_30, prev_30 = days.iloc[-30:], days.iloc[-60:-30]
    velocity_30 = float(last_30.mean())
    velocity_prev = float(prev_30.mean())
    trend_pct = (velocity_30 - velocity_prev) / velocity_prev * 100 if velocity_prev > 0 else 0.0
    volatility = float(last_30.std(ddof=1)) / velocity_30 if velocity_30 > 0 else 0.0

    plan = reorder_plan(STORE, product_id)
    current_stock = plan.stock
    avg_daily_mean, avg_daily_std = daily_demand_stats(STORE, product_id)

    return {
        "product_id": product_id,
        "product_name": str(product.get("product_name", product_id)),
        "category": str(product.get("category", "Unknown")),
        "unit_price": float(unit_price),
        "data_through": None if sales.empty else str(pd.to_datetime(sales["date"]).max().date()),
        "velocity_30": velocity_30,
        "velocity_prev": velocity_prev,
        "velocity_90": float(days.mean()),
        "trend_pct": trend_pct,
        "demand_volatility": volatility,
        "current_stock": current_stock,
        "reorder_point": plan.reorder_point,
        "reorder_qty": plan.reorder_qty,
        "lead_time_days": plan.lead_time,
        "coverage_days": current_stock / velocity_30 if velocity_30 > 0 else None,
        "avg_daily_mean": avg_daily_mean,
        "avg_daily_std": avg_daily_std,
    }


# ---------------------------------------------------------------------------
# SHAP extraction (empty while the model loads, or when it has no learned features)
# ---------------------------------------------------------------------------
def _get_shap_features(product_id: str | None = None) -> list[dict[str, Any]]:
    """SHAP features of the model that produces the forecasts, if it has any."""
    model = getattr(load_ml_model(), "model", None)
    if model is None:
        return []

    try:
        shap_df = model.get_shap_values(product_id=product_id)
        if shap_df.empty:
            return []
        return [
            {"feature": row["feature"], "importance": float(row["importance"]), "direction": row["direction"]}
            for _, row in shap_df.iterrows()
        ]
    except Exception as exc:
        LOGGER.warning("SHAP extraction failed: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Context assembly for LLM prompt
# ---------------------------------------------------------------------------
def _assemble_context(product_id: str, stats: dict[str, Any], shap_features: list[dict[str, Any]]) -> str:
    lines = [
        f"## Product: {stats['product_name']} ({stats['product_id']})",
        f"**Category:** {stats['category']}",
        f"**Unit Price:** {stats['unit_price']:,.2f} EGP",
        "",
        f"## Demand Statistics (Last 30 Days of Data, Through {stats['data_through']})",
        f"- Average daily demand: {stats['velocity_30']:.1f} units",
        f"- Previous 30-day average: {stats['velocity_prev']:.1f} units",
        f"- 90-day average: {stats['velocity_90']:.1f} units",
        f"- Demand trend: {stats['trend_pct']:+.1f}%",
        f"- Demand volatility (CV): {stats['demand_volatility']:.2f}",
        "",
        "## Inventory Position",
        f"- Current stock: {stats['current_stock']:,} units",
        f"- Reorder point: {stats['reorder_point']:,} units; suggested order now: {stats['reorder_qty']:,} units",
        f"- Supplier lead time: {stats['lead_time_days']} days",
    ]
    coverage = stats["coverage_days"]
    if coverage is None:
        lines.append("- Coverage: not applicable, no recent sales")
    else:
        lines.append(f"- Coverage at current velocity: {coverage:.1f} days")

    if coverage is not None and coverage < 14:
        lines.append("- ⚠ CRITICAL: Less than 2 weeks of stock remaining")
    elif coverage is not None and coverage > 90:
        lines.append("- ⚠ WARNING: Over 90 days of excess inventory")

    lines.append("")

    if shap_features:
        lines.append("## SHAP Feature Importance (ML Model)")
        lines.append("The trained model identified these as the most influential demand drivers:")
        for i, f in enumerate(shap_features[:10], 1):
            impact_word = "increases" if f["direction"] == "positive" else "decreases"
            lines.append(
                f"  {i}. **{f['feature']}** (importance={f['importance']:.6f}, {impact_word} demand)"
            )
    else:
        metrics = load_model_metrics()
        lines.append("## Forecast Model")
        if metrics:
            lines.append(
                f"Method in use: {metrics['method']}. Backtested accuracy: {metrics['accuracy_pct']}% "
                f"(repeating last month's sales: {metrics['baseline']['accuracy_pct']}%)."
            )
        lines.append("No SHAP values are available for it; do not cite any.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# LLM call
# ---------------------------------------------------------------------------
_OPTIONS = {
    "impact": ("low", ("high", "medium", "low")),
    "direction": ("flat", ("up", "down", "flat")),
}


def _checked(parsed: dict[str, Any]) -> dict[str, Any]:
    """The reply in the shape the UI expects; raises when an essential part is missing."""
    if not parsed.get("executive_summary") or not isinstance(parsed.get("insights"), list):
        raise ValueError(f"LLM response is missing required keys. Got: {list(parsed)}")
    insights = []
    for item in parsed["insights"]:
        if not isinstance(item, dict) or not item.get("title") or not item.get("description"):
            continue
        insight = {key: str(item.get(key) or "") for key in ("title", "description", "evidence", "factor")}
        for key, (default, allowed) in _OPTIONS.items():
            value = str(item.get(key, "")).lower()
            insight[key] = value if value in allowed else default
        insights.append(insight)
    return {
        "executive_summary": str(parsed["executive_summary"]),
        "insights": insights,
        "recommendations": [str(item) for item in parsed.get("recommendations") or []],
    }


def _build_messages(product_id: str, language: str) -> list[BaseMessage]:
    context = _assemble_context(product_id, _build_statistical_context(product_id), _get_shap_features(product_id))
    context = truncate_to_budget(context, get_input_budget("ai_insights"), label="ai_insights")
    return [
        SystemMessage(content=SUPPLY_CHAIN_INSIGHTS_PROMPT.format(context=context, language_rule=language_rule(language))),
        HumanMessage(content="Analyze this product. Return JSON only."),
    ]


@_traceable(name="generate_insights", run_type="chain")
def generate_insights(product_id: str, *, user_id: str, language: str = "en") -> dict[str, Any]:
    """AI insights for a product, written from its sales and stock figures."""
    result = complete_json("executive_insights", "ai_insights", _build_messages(product_id, language), _checked)
    hooks.on_insight_generated(product_id=product_id, result=result, user_id=user_id)
    return result


@_traceable(name="stream_insights", run_type="chain")
async def stream_insights(
    product_id: str, *, user_id: str, language: str = "en"
) -> AsyncGenerator[dict[str, Any], None]:
    """The same insights as events: status, token, result."""
    yield {"type": "status", "code": "reading", "message": "Reading sales and stock..."}
    messages = await asyncio.to_thread(_build_messages, product_id, language)
    yield {"type": "status", "code": "writing", "message": "Writing the analysis..."}
    async for event in stream_json("executive_insights", "ai_insights", messages, _checked):
        yield event
        if event["type"] == "result":
            hooks.on_insight_generated(product_id=product_id, result=event, user_id=user_id)
