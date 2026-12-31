from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.analytics import daily_demand
from backend.dependencies import require_permission
from backend.auth.rbac import Permission
from backend.globals import STORE
from backend.llm.sse import sse_response
from backend.routers.insights import insights_generate, insights_generate_stream
from backend.schemas.forecast import (
    ForecastPoint,
    ForecastPredictRequest,
    ForecastPredictResponse,
    ForecastReasoningRequest,
)
from backend.schemas.insights import InsightsGeneratePayload
from backend.services.forecast_intelligence import (
    NoSalesHistory,
    analyze_product,
    detect_anomalies,
    generate_scenarios,
    monthly_sales,
)
from backend.services.forecast_reasoning_service import stream_forecast_reasoning
from backend.services.monthly_forecast import ForecastUnavailable, monthly_predictions

router = APIRouter(prefix="/api/v1/forecast", tags=["forecasting"])


@router.post("/predict", response_model=ForecastPredictResponse)
def predict_forecast(payload: ForecastPredictRequest, user: dict = Depends(require_permission(Permission.GENERATE_FORECASTS))):
    try:
        import pandas as pd

        n_months = max(1, payload.horizon_days // 30)
        monthly_summary = monthly_predictions(payload.product_id, n_months)

        sales = STORE.sales_daily()
        qty_col = "qty" if "qty" in sales.columns else "total_qty"
        history = sales.loc[sales["product_id"] == payload.product_id, ["date", "product_id", qty_col]].copy()
        history[qty_col] = pd.to_numeric(history[qty_col], errors="coerce")
        # The last 30 calendar days of data; days without a sale count as zero, as they do
        # in the monthly totals the forecast is compared with.
        end = None if sales.empty else pd.to_datetime(sales["date"]).max().normalize()
        recent = daily_demand(history, 30, end)
        daily_sales = recent.sum(axis=1) if not recent.empty else pd.Series(dtype=float)
        historical_points = [
            ForecastPoint(date=day.strftime("%Y-%m-%d"), actual=float(quantity))
            for day, quantity in daily_sales.items()
        ]

        # The model predicts monthly totals. Chart the daily average within each calendar month.
        forecast_points = []
        for prediction in monthly_summary:
            period = pd.Period(prediction.period, freq="M")
            days = min(period.days_in_month, payload.horizon_days - len(forecast_points))
            if days <= 0:
                break

            def per_day(monthly: float | None, length: int = period.days_in_month) -> float | None:
                return None if monthly is None else round(monthly / length, 2)

            forecast_points.extend(
                ForecastPoint(
                    date=day.strftime("%Y-%m-%d"),
                    forecast=per_day(prediction.predicted_demand),
                    lower=per_day(prediction.demand_low),
                    upper=per_day(prediction.demand_high),
                )
                for day in pd.date_range(period.start_time, periods=days)
            )

        return ForecastPredictResponse(
            product_id=payload.product_id,
            horizon_days=payload.horizon_days,
            series=historical_points + forecast_points,
            monthly_summary=monthly_summary,
            data_through=None if end is None else end.strftime("%Y-%m-%d"),
        )
    except ForecastUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


# The same work as /insights/generate, under the address older clients use.
@router.post("/insights")
def forecast_insights(
    payload: InsightsGeneratePayload, user=Depends(require_permission(Permission.GENERATE_INSIGHTS))
):
    return {"insights": insights_generate(payload, user)}


@router.post("/insights/stream")
def forecast_insights_stream(
    payload: InsightsGeneratePayload, user=Depends(require_permission(Permission.GENERATE_INSIGHTS))
):
    return insights_generate_stream(payload, user)


@router.post("/reasoning/stream")
def forecast_reasoning_stream(
    payload: ForecastReasoningRequest,
    user=Depends(require_permission(Permission.GENERATE_FORECASTS)),
):
    """Explain a product's forecast as SSE events."""
    _require_history(payload.product_id)
    return sse_response(
        stream_forecast_reasoning(
            payload.product_id,
            months=payload.horizon_days // 30,
            question=payload.question,
            language=payload.language,
        )
    )


# -----------------------------------------------------------------------------
# Analysis of a product's own sales history (no LLM)
# -----------------------------------------------------------------------------
def _require_history(product_id: str) -> None:
    try:
        monthly_sales(product_id)
    except NoSalesHistory as exc:
        raise HTTPException(status_code=404, detail="No sales history for this product") from exc


@router.get("/intelligence/analyze")
def forecast_intelligence_analyze(
    product_id: str = Query(..., description="Product ID"),
    user=Depends(require_permission(Permission.VIEW_FORECASTS)),
):
    """Trend over the last year, seasonality by month and measured forecast accuracy."""
    _require_history(product_id)
    return {"product_id": product_id, "analysis": analyze_product(product_id)}


@router.get("/intelligence/scenarios")
def forecast_intelligence_scenarios(
    product_id: str = Query(..., description="Product ID"),
    months: int = Query(3, ge=1, le=12),
    user=Depends(require_permission(Permission.VIEW_FORECASTS)),
):
    """Low, expected and high demand for the coming months."""
    _require_history(product_id)
    try:
        return {"product_id": product_id, "scenarios": generate_scenarios(product_id, months)}
    except ForecastUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/intelligence/anomalies")
def forecast_intelligence_anomalies(
    product_id: str = Query(..., description="Product ID"),
    user=Depends(require_permission(Permission.VIEW_FORECASTS)),
):
    """Weeks of the last two years with unusually high or low sales."""
    _require_history(product_id)
    return {"product_id": product_id, "anomalies": detect_anomalies(product_id)}
