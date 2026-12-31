from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from celery import shared_task

from backend.analytics import load_model_metrics
from backend.services.forecast_persistence import upsert_forecast_results
from backend.services.model_training import train
from ml_platform.models.demand_forecasting_pipeline import ForecastModel

LOGGER = logging.getLogger(__name__)


def _trained_model() -> ForecastModel:
    try:
        return ForecastModel.load()
    except Exception as exc:
        LOGGER.warning("No usable saved model (%s), training one", exc)
        return train(wait=True)


@shared_task(bind=True, max_retries=3, default_retry_delay=60, queue="ml")
def generate_forecast_batch(
    self,
    tenant_id: str,
    product_ids: list[str] | None = None,
) -> dict[str, Any]:
    LOGGER.info("Starting forecast batch for tenant=%s products=%s", tenant_id, product_ids)
    try:
        forecasts = _trained_model().predict_all(n_months=3)
        if product_ids:
            forecasts = forecasts[forecasts["product_id"].isin(product_ids)]
        saved = upsert_forecast_results(forecasts)
    except Exception as exc:
        LOGGER.error("Forecast batch failed: %s", exc)
        raise self.retry(exc=exc)
    products = 0 if forecasts.empty else int(forecasts["product_id"].nunique())
    LOGGER.info("Forecast batch complete: %d products, %s", products, saved)
    return {"tenant_id": tenant_id, "products": products, **saved}


@shared_task(bind=True, max_retries=2, default_retry_delay=300, queue="ml")
def train_model(
    self,
    tenant_id: str,
    model_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    LOGGER.info("Training model for tenant=%s", tenant_id)
    if model_params:
        LOGGER.warning("Ignoring model_params: the pipeline chooses its method by backtest")
    model = train(wait=True)
    LOGGER.info("Model training complete (%s)", model.method)
    return {"tenant_id": tenant_id, "metrics": model.metrics}


@shared_task(bind=True, queue="ml")
def evaluate_model(
    self,
    tenant_id: str,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Return the backtest scores measured when the current model was trained."""
    metrics = load_model_metrics()
    LOGGER.info("Model evaluation for tenant=%s: %s%%", tenant_id, metrics.get("accuracy_pct"))
    return {"tenant_id": tenant_id, "model_id": model_id, "metrics": metrics}
