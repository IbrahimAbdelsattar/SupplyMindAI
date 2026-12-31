"""One place that trains the demand model and puts the result into use.

The API, the scheduled loop, startup and the worker all retrain through here, so two runs
never write the model files at once and every reader switches to the new model together.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from backend.knowledge import hooks

LOGGER = logging.getLogger(__name__)

_training_lock = threading.Lock()


class TrainingInProgress(RuntimeError):
    """Another training run has not finished yet."""


def train(*, wait: bool = False) -> Any:
    """Train on current data and save the model files. Returns the trained ForecastModel."""
    if not _training_lock.acquire(blocking=wait):
        raise TrainingInProgress("The model is already being trained")
    try:
        from ml_platform.models.demand_forecasting_pipeline import ForecastModel

        model = ForecastModel().fit()
        model.save_forecast(n_months=3)
        return model
    finally:
        _training_lock.release()


def retrain_and_activate(*, wait: bool = False) -> Any:
    """Train, then switch the running application to the new model and forecast."""
    import backend.globals as bg

    model = train(wait=wait)
    service = bg.load_ml_model()
    if service is not None:
        service.use_model(model)
    if bg.FORECAST_INTELLIGENCE is not None:
        bg.FORECAST_INTELLIGENCE.load_forecast_results()
    hooks.on_model_ready()
    LOGGER.info("Retrained model is in use (%s)", model.method)
    return model
