"""Demand forecast service: the trained ForecastModel, with a plain average as a stopgap."""

from __future__ import annotations

import logging
import os
import threading
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:
    from backend.globals import DataStore

LOGGER = logging.getLogger(__name__)


class DemandForecastService:
    """Loads the trained model in the background and answers predict() from it."""

    def __init__(self, store: "DataStore", model_path: Path | None = None) -> None:
        self._store = store
        self._forecast_model: Any = None
        threading.Thread(target=self._load_forecast_model, args=(model_path,), daemon=True).start()

    def _load_forecast_model(self, model_path: Path | None = None) -> None:
        from ml_platform.models.demand_forecasting_pipeline import ForecastModel

        path = self._resolve_model_path(model_path)
        if path is not None and path.exists():
            try:
                model = ForecastModel.load(str(path))
                self.use_model(model)
                LOGGER.info("ForecastModel loaded from %s (products=%d)", path, len(model.products))
                return
            except Exception as exc:
                LOGGER.warning("Could not load the saved ForecastModel: %s", exc)

        LOGGER.info("Training ForecastModel because no usable saved model was found")
        try:
            from backend.services.model_training import train

            self.use_model(train(wait=True))
        except Exception as exc:
            LOGGER.critical("Training failed: %s. Forecasts fall back to product averages", exc)

    def use_model(self, model: Any) -> None:
        """Switch to another trained model; requests in flight finish on the old one."""
        self._forecast_model = model

    @property
    def model(self) -> Any:
        return self._forecast_model

    @staticmethod
    def _resolve_model_path(model_path: Path | None = None) -> Path | None:
        candidates = [model_path] if model_path is not None else []
        if os.getenv("MODEL_PATH"):
            candidates.append(Path(os.environ["MODEL_PATH"]))
        candidates.append(
            Path(__file__).resolve().parents[1] / "ml_platform" / "models" / "demand_model_pipeline.pkl"
        )
        return next((path for path in candidates if path.exists()), candidates[0])

    @property
    def is_trained_model_loaded(self) -> bool:
        return self._forecast_model is not None

    def predict(
        self, product_id: str, n_months: int = 3, *, start_period: pd.Period | None = None
    ) -> pd.DataFrame:
        model = self._forecast_model
        if model is not None:
            try:
                out = model.predict(product_id, n_months=n_months, start_period=start_period)
                if isinstance(out, pd.DataFrame) and not out.empty:
                    return out
            except Exception as exc:
                LOGGER.warning("ForecastModel.predict failed for %s: %s", product_id, exc)
        return self._average_forecast(product_id, n_months, start_period=start_period)

    def _average_forecast(
        self, product_id: str, n_months: int, *, start_period: pd.Period | None = None
    ) -> pd.DataFrame:
        """Average monthly sales, used only while no trained model is available.

        Its accuracy has not been measured here, so it carries no confidence figure.
        """
        from ml_platform.models.demand_forecasting_pipeline import demand_trend, monthly_histories

        sales = self._store.sales_daily()
        if "qty" not in sales.columns and "total_qty" in sales.columns:
            sales = sales.rename(columns={"total_qty": "qty"})
        history = monthly_histories(sales[sales["product_id"] == product_id]).get(product_id)
        if history is None:
            return pd.DataFrame()

        demand = int(round(float(history.demand.mean())))
        price = None
        if "revenue" in sales.columns:
            recent = sales[
                (sales["product_id"] == product_id)
                & (sales["date"] > sales["date"].max() - pd.DateOffset(months=12))
            ]
            if recent["qty"].sum() > 0:
                price = float(recent["revenue"].sum() / recent["qty"].sum())

        first = history.end + 1
        wanted = start_period if start_period is not None else pd.Period(date.today(), freq="M")
        first = max(first, wanted)
        trend = demand_trend(history.demand)
        return pd.DataFrame([
            {
                "product_id": product_id,
                "period": str(first + i),
                "predicted_demand": demand,
                "demand_trend": trend,
                "confidence_level": None,
                "revenue_forecast": None if price is None else round(demand * price, 2),
            }
            for i in range(max(1, n_months))
        ])
