from __future__ import annotations

import time
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends
from scipy.stats import ks_2samp

from backend.analytics import load_model_metrics, model_status
from backend.auth.rbac import Permission
from backend.dependencies import require_permission
from backend.globals import DATA_DIR, STORE, load_ml_model

router = APIRouter(prefix="/api/v1/mlops", tags=["mlops"])

DRIFT_RECENT_DAYS = 90
DRIFT_P_VALUE = 0.05


def model_accuracy_history(metrics: dict, months: int = 12) -> list[dict]:
    """Backtested accuracy per month: each month was forecast from the months before it."""
    return [
        {
            "date": point["period"],
            "accuracy": point["accuracy_pct"],
            "baseline": point["baseline_accuracy_pct"],
        }
        for point in metrics.get("backtest", [])[-months:]
        if point.get("accuracy_pct") is not None
    ]


def _compute_drift() -> list[dict]:
    """Two-sample Kolmogorov-Smirnov test: the last 90 days against the year before them.

    The drift score is the KS statistic (0 = same distribution, 1 = no overlap). A p-value
    under 0.05 means the difference is larger than chance would explain. Products are
    compared relative to their own average, so a change in the product mix is not mistaken
    for a change in price or demand.
    """
    sales = STORE.sales_daily()
    inventory = STORE.inventory()
    if sales.empty:
        return []
    end = pd.to_datetime(sales["date"]).max()
    recent_from = end - pd.Timedelta(days=DRIFT_RECENT_DAYS)
    before_from = recent_from - pd.Timedelta(days=365)

    def compare(feature: str, frame: pd.DataFrame, column: str, *, per_product: bool) -> dict | None:
        frame = frame[(frame["date"] > before_from) & (frame["date"] <= end)]
        values = pd.to_numeric(frame[column], errors="coerce")
        before = frame["date"] <= recent_from
        if per_product:
            values = values / frame["product_id"].map(values[before].groupby(frame["product_id"]).mean())
        old, new = values[before].dropna(), values[~before].dropna()
        if len(old) < 20 or len(new) < 20:
            return None
        test = ks_2samp(old, new)
        return {
            "feature": feature,
            "status": "warning" if test.pvalue < DRIFT_P_VALUE else "healthy",
            "drift": round(float(test.statistic), 3),
            "p_value": round(float(test.pvalue), 4),
            "test": "KS",
        }

    qty_col = "qty" if "qty" in sales.columns else "total_qty"
    results = []
    per_day = (
        sales.groupby("date")[qty_col].sum()
        .reindex(pd.date_range(before_from + pd.Timedelta(days=1), end, freq="D"), fill_value=0)
        .rename_axis("date").reset_index(name="qty")
    )
    results.append(compare("demand_qty", per_day, "qty", per_product=False))
    if not inventory.empty:
        # Stock on consecutive days is nearly the same number, which would make the test
        # see drift everywhere; one reading a week keeps the readings close to independent.
        weekly = inventory[(end - pd.to_datetime(inventory["date"])).dt.days % 7 == 0]
        results.append(compare("stock_level", weekly, "stock", per_product=True))
    if "price" in sales.columns:
        results.append(compare("unit_price", sales, "price", per_product=True))
    return [r for r in results if r is not None]


def _compute_retraining_history(metrics: dict) -> list[dict]:
    """The last training run. Earlier runs are not recorded, so none are listed."""
    trained_at = metrics.get("trained_at")
    if not trained_at:
        return []
    return [{
        "date": trained_at[:10],
        "method": metrics.get("method"),
        "status": "completed",
        "accuracy": metrics.get("accuracy_pct"),
    }]


def _measure_latency_ms() -> float | None:
    """Time one real 3-month forecast; None while no trained model is loaded."""
    model = getattr(load_ml_model(), "model", None)
    if model is None or not model.products:
        return None
    started = time.perf_counter()
    model.predict(model.products[0], n_months=3)
    return round((time.perf_counter() - started) * 1000, 1)


def _compute_system_metrics() -> dict:
    """System resource usage; None for anything that cannot be measured here."""
    try:
        import psutil
        return {
            "cpu": psutil.cpu_percent(interval=0.1),
            "memory": psutil.virtual_memory().percent,
            "gpu": None,
        }
    except ImportError:
        return {"cpu": None, "memory": None, "gpu": None}


@router.get("/metrics")
def mlops_metrics(user: dict = Depends(require_permission(Permission.VIEW_MLOPS))):
    metrics = load_model_metrics()
    history = _compute_retraining_history(metrics)
    sales = STORE.sales_daily()
    data_through = None if sales.empty else pd.to_datetime(sales["date"]).max().date()
    has_data = (DATA_DIR / "sales_daily.csv").exists() and (DATA_DIR / "inventory.csv").exists()

    return {
        "modelAccuracy": model_accuracy_history(metrics),
        "dataDrift": _compute_drift(),
        "retrainingHistory": history,
        "system": _compute_system_metrics(),
        "status": {
            "modelStatus": model_status(metrics),
            "method": metrics.get("method"),
            "accuracy": metrics.get("accuracy_pct"),
            "baselineAccuracy": (metrics.get("baseline") or {}).get("accuracy_pct"),
            "horizonMonths": metrics.get("horizon_months"),
            "lastRetrained": history[0]["date"] if history else None,
            "pipelineStatus": "active" if has_data else "inactive",
            "dataThrough": str(data_through) if data_through else None,
            "dataAgeDays": (datetime.now().date() - data_through).days if data_through else None,
            "inferenceLatencyMs": _measure_latency_ms(),
        },
    }


@router.get("/langsmith")
def mlops_langsmith(user: dict = Depends(require_permission(Permission.VIEW_MLOPS))):
    """Return LangSmith agent tracing data."""
    from backend.services.langsmith_tracing_service import fetch_tracing_data
    return fetch_tracing_data()
