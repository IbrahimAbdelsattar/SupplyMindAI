"""Explains a product's forecast in words, from figures the server looks up itself."""

from __future__ import annotations

import asyncio
from typing import Any, AsyncGenerator

import pandas as pd
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from backend.analytics import load_model_metrics, reorder_plan, supplier_info
from backend.globals import STORE
from backend.llm.executive_prompts import FORECAST_REASONING_PROMPT
from backend.llm.limits import get_input_budget, truncate_to_budget
from backend.llm.structured import language_rule, stream_json
from backend.services.forecast_intelligence import monthly_sales
from backend.services.monthly_forecast import monthly_predictions

RECENT_MONTHS = 6


def build_forecast_context(product_id: str, months: int) -> str:
    products = STORE.products()
    product = products[products["product_id"].astype(str) == product_id].iloc[0]
    predictions = monthly_predictions(product_id, months)
    sold = monthly_sales(product_id)
    plan = reorder_plan(STORE, product_id)
    supplier = supplier_info(STORE, product_id)
    metrics = load_model_metrics()

    lines = [
        f"Product: {product['product_name']} ({product_id}), category {product.get('category', 'unknown')}",
        f"Last complete month with recorded sales: {sold.index[-1]}. The forecast starts in {predictions[0].period}.",
        "",
        "Forecast:",
    ]
    for month in predictions:
        line = f"- {month.period}: {month.predicted_demand:,.0f} units"
        if month.demand_low is not None and month.demand_high is not None:
            line += f" (likely {month.demand_low:,.0f} to {month.demand_high:,.0f})"
        if month.revenue_forecast is not None:
            line += f", revenue {month.revenue_forecast:,.0f} EGP"
        # The same month in the last year that has it, for the season.
        earlier = [period for period in sold.index if period.month == pd.Period(month.period, freq="M").month]
        if earlier:
            line += f"; sold {sold[earlier[-1]]:,.0f} in {earlier[-1]}"
        lines.append(line)

    lines += ["", "Recorded sales:"]
    lines += [f"- {period}: {units:,.0f} units" for period, units in sold.tail(RECENT_MONTHS).items()]
    if len(sold) >= 24:
        change = sold.tail(12).sum() / max(sold.iloc[-24:-12].sum(), 1) - 1
        lines.append(f"- Last 12 months compared with the 12 before: {change:+.1%}")

    lines += [
        "",
        "Stock and supply:",
        f"- On hand {plan.stock:,} units, enough for {plan.coverage_days:.1f} days at {plan.daily_demand:.1f} units a day",
        f"- Reorder point {plan.reorder_point:,}, safety stock {plan.safety_stock:,}, suggested order now {plan.reorder_qty:,}",
        f"- Lead time {plan.lead_time} days",
    ]
    if supplier.get("name"):
        lines.append(f"- Most reliable supplier: {supplier['name']}")

    lines += ["", "Forecast quality:"]
    if predictions[0].confidence_level is not None:
        lines.append(f"- Accuracy for this product on past months: {predictions[0].confidence_level:.1f}%")
    if metrics:
        lines.append(
            f"- Accuracy over all products: {metrics['accuracy_pct']}%; "
            f"repeating last month's sales would give {metrics['baseline']['accuracy_pct']}%"
        )
    return "\n".join(lines)


def _checked(parsed: dict[str, Any]) -> dict[str, Any]:
    if not parsed.get("summary"):
        raise ValueError(f"LLM response has no summary. Got: {list(parsed)}")
    result: dict[str, Any] = {"summary": str(parsed["summary"])}
    for key in ("risks", "recommendations", "revenue_opportunities"):
        entries = parsed.get(key)
        result[key] = [
            {name: str(value or "") for name, value in entry.items()}
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and entry.get("title")
        ]
    return result


def _build_messages(product_id: str, months: int, question: str | None, language: str) -> list[BaseMessage]:
    context = truncate_to_budget(
        build_forecast_context(product_id, months), get_input_budget("forecast_reasoning"), label="forecast_reasoning"
    )
    request = "Analyze this forecast. Return JSON only."
    if question:
        request += f" Pay special attention to: {question}"
    return [
        SystemMessage(content=FORECAST_REASONING_PROMPT.format(context=context, language_rule=language_rule(language))),
        HumanMessage(content=request),
    ]


async def stream_forecast_reasoning(
    product_id: str, *, months: int, question: str | None = None, language: str = "en"
) -> AsyncGenerator[dict[str, Any], None]:
    """Events: status, token, result."""
    yield {"type": "status", "code": "reading", "message": "Reading the forecast and past sales..."}
    messages = await asyncio.to_thread(_build_messages, product_id, months, question, language)
    yield {"type": "status", "code": "writing", "message": "Writing the analysis..."}
    async for event in stream_json("forecast", "forecast_reasoning", messages, _checked):
        yield event
