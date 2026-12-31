"""Trend, seasonality, scenarios and unusual weeks, computed from a product's own sales."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from backend.globals import STORE
from backend.services.monthly_forecast import monthly_predictions

TREND_THRESHOLD = 0.05  # a smaller change over a year is called stable
ANOMALY_Z = 3.5  # the usual cut-off for a score based on the median
ANOMALY_WEEKS = 104
ANOMALY_WINDOW = 13


class NoSalesHistory(LookupError):
    """The product has never been sold, so there is nothing to analyze."""


def _product_sales(product_id: str) -> tuple[pd.Series, pd.Timestamp, pd.Timestamp]:
    """Units per day a sale was recorded, and the first and last day of the product's data.

    The last day is that of all sales: a product nobody bought lately did sell zero.
    """
    sales = STORE.sales_daily()
    mine = sales[sales["product_id"].astype(str) == product_id] if not sales.empty else sales
    if mine.empty:
        raise NoSalesHistory(product_id)
    column = "qty" if "qty" in sales.columns else "total_qty"
    dates = pd.to_datetime(mine["date"]).dt.normalize()
    units = pd.to_numeric(mine[column], errors="coerce").fillna(0).groupby(dates).sum()
    return units, units.index.min(), pd.to_datetime(sales["date"]).max().normalize()


def monthly_sales(product_id: str) -> pd.Series:
    """Units sold per complete calendar month, with zeros for months without a sale."""
    units, first, last = _product_sales(product_id)
    end = last.to_period("M")
    if last.day < end.days_in_month:
        end -= 1
    start = first.to_period("M")
    if start > end:
        raise NoSalesHistory(product_id)
    return units.groupby(units.index.to_period("M")).sum().reindex(pd.period_range(start, end, freq="M"), fill_value=0)


def analyze_product(product_id: str) -> dict[str, Any]:
    monthly = monthly_sales(product_id)
    result: dict[str, Any] = {
        "product_id": product_id,
        "data_through": str(monthly.index[-1]),
        "months_of_history": len(monthly),
        "avg_monthly_demand": round(float(monthly.tail(12).mean()), 1),
        "trend": None,
        "change_vs_year_before_pct": None,
        "seasonality": None,
        "forecast_accuracy_pct": None,
    }

    if len(monthly) >= 24:  # whole years, so the season does not look like a trend
        before = float(monthly.iloc[-24:-12].sum())
        if before > 0:
            change = float(monthly.iloc[-12:].sum()) / before - 1
            result["change_vs_year_before_pct"] = round(change * 100, 1)
            result["trend"] = (
                "increasing" if change > TREND_THRESHOLD else "decreasing" if change < -TREND_THRESHOLD else "stable"
            )
        # Each month as a share of its own year's average, then averaged over the years.
        years = [monthly.iloc[len(monthly) - 12 * (n + 1): len(monthly) - 12 * n] for n in range(len(monthly) // 12)]
        ratios = pd.concat([year / year.mean() for year in years if year.mean() > 0])
        index = ratios.groupby(ratios.index.month).mean()
        result["seasonality"] = {
            "index_by_month": {int(month): round(float(value), 2) for month, value in index.items()},
            "peak_month": int(index.idxmax()),
            "low_month": int(index.idxmin()),
            "years": len(years),
        }

    try:
        result["forecast_accuracy_pct"] = monthly_predictions(product_id, 1)[0].confidence_level
    except Exception:  # the model is still loading; the rest does not depend on it
        pass
    return result


def generate_scenarios(product_id: str, months: int = 3) -> dict[str, Any]:
    """Low, expected and high demand. Low and high held 8 out of 10 months in backtests."""
    monthly_sales(product_id)  # raises for a product without sales
    predictions = monthly_predictions(product_id, months)

    def scenario(field: str) -> dict[str, Any] | None:
        values = [getattr(month, field) for month in predictions]
        if None in values:  # the range was never measured for this product
            return None
        return {
            "total_units": round(sum(values)),
            "months": {month.period: round(value) for month, value in zip(predictions, values)},
        }

    return {
        "low": scenario("demand_low"),
        "expected": scenario("predicted_demand"),
        "high": scenario("demand_high"),
    }


def detect_anomalies(product_id: str) -> list[dict[str, Any]]:
    """Weeks of the last two years that sold far more or less than the weeks around them."""
    units, first, last = _product_sales(product_id)
    daily = units.reindex(pd.date_range(first, last, freq="D"), fill_value=0)
    # Seven-day blocks counted back from the last day, so no week is cut short.
    weeks = len(daily) // 7
    if weeks < ANOMALY_WINDOW:
        return []
    values = daily.to_numpy(dtype=float)[len(daily) - weeks * 7:].reshape(weeks, 7).sum(axis=1)
    weekly = pd.Series(values, index=daily.index[len(daily) - weeks * 7:: 7])

    typical = weekly.rolling(ANOMALY_WINDOW, center=True, min_periods=ANOMALY_WINDOW // 2 + 1).median()
    deviation = weekly - typical
    spread = float(np.median(np.abs(deviation - deviation.median()))) / 0.6745
    if spread == 0:  # most weeks sell exactly the same; use the average deviation instead
        spread = float(deviation.abs().mean()) * 1.2533
    if spread == 0:
        return []
    scores = deviation / spread
    found = scores.tail(ANOMALY_WEEKS)
    found = found[found.abs() >= ANOMALY_Z]
    return [
        {
            "week_start": week.strftime("%Y-%m-%d"),
            "units": int(weekly[week]),
            "typical_units": int(round(typical[week])),
            "direction": "high" if score > 0 else "low",
            "score": round(float(score), 1),
        }
        for week, score in found.sort_index(ascending=False).items()
    ]
