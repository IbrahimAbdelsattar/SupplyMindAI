"""The demand model must not see the month it predicts, and must report measured accuracy."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend import analytics
from backend.services import model_training
from ml_platform.models import demand_forecasting_pipeline as pipeline


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    """A model trained on the project's data, writing its files to a temporary folder."""
    out = tmp_path_factory.mktemp("models")
    patch = pytest.MonkeyPatch()
    patch.setattr(pipeline, "MODEL_OUT", str(out / "model.pkl"))
    patch.setattr(pipeline, "METRICS_OUT", str(out / "model_metrics.json"))
    patch.setattr(pipeline, "FUTURE_OUT", str(out / "future_forecast.csv"))
    patch.setattr(pipeline, "SHAP_OUT", str(out / "shap_summary.csv"))
    yield pipeline.ForecastModel().fit(), out
    patch.undo()


def _sales(rows: list[tuple[str, str, int]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=["date", "product_id", "qty"])
    frame["date"] = pd.to_datetime(frame["date"])
    return frame


def test_a_month_does_not_influence_its_own_features_or_forecast():
    def history(last: float) -> dict:
        demand = np.append(100.0 + np.arange(35.0) % 7, last)
        return {"A": pipeline.History(start=pd.Period("2021-01", freq="M"), demand=demand)}

    normal, extreme = history(100.0), history(9_999.0)
    x_normal, y_normal = pipeline.training_table(normal)
    x_extreme, y_extreme = pipeline.training_table(extreme)
    pd.testing.assert_frame_equal(x_normal, x_extreme)
    assert y_normal[-1] != y_extreme[-1]

    def last_forecasts(histories: dict) -> list[float]:
        rows = pipeline.backtest(histories)
        return list(rows[rows["period"] == rows["period"].max()]["predicted"])

    assert last_forecasts(normal) == pytest.approx(last_forecasts(extreme))


def test_products_do_not_influence_each_other():
    dates = pd.date_range("2021-01-01", "2023-12-31", freq="D")
    rng = np.random.default_rng(1)
    a = pd.DataFrame({"date": dates, "product_id": "A", "qty": rng.integers(1, 9, len(dates))})
    b = pd.DataFrame({"date": dates, "product_id": "B", "qty": 500})
    alone = pipeline.monthly_histories(a)["A"].demand
    together = pipeline.monthly_histories(pd.concat([a, b]))["A"].demand
    np.testing.assert_array_equal(alone, together)


def test_months_without_sales_count_as_zero_and_unfinished_month_is_dropped():
    sales = _sales([("2024-01-10", "A", 30), ("2024-03-31", "A", 60), ("2024-04-02", "A", 5)])
    history = pipeline.monthly_histories(sales)["A"]
    assert list(history.demand) == [30, 0, 60]
    assert str(history.end) == "2024-03"


def test_reported_accuracy_is_honest_and_beats_the_baseline(trained):
    model, out = trained
    metrics = json.loads(Path(out / "model_metrics.json").read_text())
    assert metrics["accuracy_pct"] > metrics["baseline"]["accuracy_pct"]
    # Accuracy near 100% on this noisy data means a feature leaks the answer.
    assert 70 < metrics["accuracy_pct"] < 92
    assert metrics["accuracy_pct"] == pytest.approx(100 * (1 - metrics["wape"]), abs=0.1)
    assert model.method in pipeline.CANDIDATES


def test_committed_metrics_are_the_ones_the_pipeline_produces(trained):
    model, _ = trained
    committed = analytics.load_model_metrics()
    assert committed["method"] == model.metrics["method"]
    assert committed["accuracy_pct"] == pytest.approx(model.metrics["accuracy_pct"], abs=1.0)


def test_predict_writes_nothing_and_ranges_contain_the_forecast(trained):
    model, out = trained
    before = {p.name: p.stat().st_mtime_ns for p in out.iterdir()}
    forecast = model.predict(model.products[0], n_months=3)
    assert {p.name: p.stat().st_mtime_ns for p in out.iterdir()} == before
    assert list(forecast["period"]) == ["2025-01", "2025-02", "2025-03"]
    assert (forecast["demand_low"] <= forecast["predicted_demand"]).all()
    assert (forecast["predicted_demand"] <= forecast["demand_high"]).all()


def test_months_beyond_the_backtest_have_no_confidence(trained):
    model, _ = trained
    far = pd.Period("2024-12", freq="M") + pipeline.MAX_HORIZON + 1
    row = model.predict(model.products[0], n_months=1, start_period=far).iloc[0]
    assert pd.isna(row["confidence_level"])


def test_saved_model_loads_and_predicts_the_same(trained):
    model, out = trained
    loaded = pipeline.ForecastModel.load(str(out / "model.pkl"))
    pd.testing.assert_frame_equal(loaded.predict_all(3), model.predict_all(3))


def test_old_metrics_without_a_baseline_are_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "MODELS_DIR", tmp_path)
    (tmp_path / "model_metrics.json").write_text(json.dumps({"r2": 0.9984, "accuracy_pct": 98.5}))
    assert analytics.load_model_metrics() == {}
    assert analytics.model_status({}) == "unknown"


def test_second_training_run_is_refused_while_one_is_running():
    assert model_training._training_lock.acquire(blocking=False)
    try:
        with pytest.raises(model_training.TrainingInProgress):
            model_training.train()
    finally:
        model_training._training_lock.release()


def test_training_endpoint_answers_409_while_busy(monkeypatch):
    from fastapi import HTTPException

    from backend.routers import quick_actions

    def busy() -> None:
        raise model_training.TrainingInProgress("busy")

    monkeypatch.setattr(model_training, "retrain_and_activate", busy)
    with pytest.raises(HTTPException) as error:
        quick_actions._retrain()
    assert error.value.status_code == 409


def test_missing_confidence_is_stored_as_zero(trained):
    from backend.db import ForecastResult, SessionLocal, create_tables
    from backend.services.forecast_persistence import upsert_forecast_results

    model, _ = trained
    create_tables()
    row = model.predict(model.products[0], n_months=1)
    row["confidence_level"] = None
    row["period"] = "1999-01"
    assert upsert_forecast_results(row)["inserted"] == 1
    with SessionLocal.begin() as db:
        stored = db.query(ForecastResult).filter(ForecastResult.period == "1999-01").one()
        assert stored.confidence_level == 0.0
        db.delete(stored)
