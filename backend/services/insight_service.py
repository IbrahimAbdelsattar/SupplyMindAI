from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd

from backend.analytics import daily_demand, daily_demand_stats, latest_inventory_level, load_model_metrics
from backend.globals import STORE, load_ml_model
from backend.knowledge.langsmith_tracing import configure_langsmith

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

    current_stock = latest_inventory_level(STORE, product_id)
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
        f"**Unit Price:** ${stats['unit_price']:.2f}",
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
        lines.append("The trained XGBoost model identified these as the most influential demand drivers:")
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
# LLM invocation — ALWAYS runs (raises on failure, no silent fallback)
# ---------------------------------------------------------------------------
@_traceable(name="insight_invoke_llm", run_type="llm")
def _invoke_llm(context: str) -> dict[str, Any]:
    """Call the LLM for supply chain reasoning. Raises if LLM not configured."""
    from backend.ai.orchestrator.model_registry import ModelRegistry
    from backend.ai.orchestrator.prompt_registry import PromptRegistry
    from backend.llm.limits import get_input_budget, truncate_to_budget
    from langchain_core.messages import HumanMessage, SystemMessage

    llm = ModelRegistry.get_model("executive_insights")
    if llm is None:
        raise RuntimeError(
            "AI Insights requires an LLM. Configure OMNIROUTE_API_KEY, OPENROUTER_API_KEY or LLM_REASONING_API_KEY."
        )

    # Truncate context to token budget
    budget = get_input_budget("ai_insights")
    context = truncate_to_budget(context, budget, label="ai_insights")

    base_prompt = PromptRegistry.get_prompt("executive_insights")
    from backend.llm.executive_prompts import SUPPLY_CHAIN_INSIGHTS_PROMPT
    full_prompt = base_prompt + "\n\n" + SUPPLY_CHAIN_INSIGHTS_PROMPT.format(context=context)

    system_msg = SystemMessage(content=full_prompt)
    human_msg = HumanMessage(content="Analyze the supply chain data provided in the system message. Return JSON only.")

    from backend.llm.monitor import monitor_llm_call
    from backend.llm.client import get_active_provider

    try:
        with monitor_llm_call(feature="ai_insights", model=llm.model_name if hasattr(llm, "model_name") else "unknown", provider=get_active_provider()) as ctx:
            response = llm.invoke([system_msg, human_msg])
            ctx["record_tokens"](response, input_len=len(context), output_len=0)
        content = response.content if hasattr(response, "content") else str(response)

    except Exception as exc:
        raise

    LOGGER.debug("LLM raw response (first 500 chars): %.500s", content)

    # Extract JSON from LLM response (handles markdown fences, preamble text, etc.)
    text = str(content).strip()

    # Try direct parse first
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Strip markdown fences
        if "```" in text:
            # Extract content between first ``` and last ```
            parts = text.split("```")
            if len(parts) >= 3:
                text = parts[1]
                if text.startswith(("json\n", "json\r\n")):
                    text = text.split("\n", 1)[-1]
                text = text.strip()
        # Find first { ... last } block
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            text = text[first_brace : last_brace + 1]
        parsed = json.loads(text)

    # Validate the LLM output matches the expected schema
    if not ("insights" in parsed and "executive_summary" in parsed and "recommendations" in parsed):
        raise ValueError(
            f"LLM response missing required keys. Got: {list(parsed.keys())}"
        )

    # Validate each insight has required fields
    for i, insight in enumerate(parsed["insights"]):
        for key in ("title", "description", "impact", "direction", "factor", "confidence"):
            if key not in insight:
                raise ValueError(f"Insight #{i} missing required field: {key}")

    return parsed


# ---------------------------------------------------------------------------
# Public API — LLM is mandatory, SHAP enriches when available
# ---------------------------------------------------------------------------
@_traceable(name="generate_insights", run_type="chain")
def generate_insights(product_id: str) -> dict[str, Any]:
    """
    Generate AI insights for a product using LLM reasoning.

    Flow:
      1. Build context from CSV stats
      2. If the forecast model has SHAP values, include them in the context
      3. ALWAYS invoke LLM for reasoning (raises if unavailable)
      4. Parse and return LLM response
    """
    # Step 1: Fast CSV stats (always available)
    stats = _build_statistical_context(product_id)

    # Step 2: SHAP features (empty when the model has none)
    shap_features = _get_shap_features(product_id)

    # Step 3: Assemble context for LLM
    context = _assemble_context(product_id, stats, shap_features)

    # Step 4: LLM reasoning — mandatory
    result = _invoke_llm(context)

    LOGGER.info("LLM-powered insights generated for %s", product_id)
    return result
