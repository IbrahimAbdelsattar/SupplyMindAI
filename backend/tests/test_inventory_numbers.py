"""Stock and demand figures shown across the app must follow one definition."""
from __future__ import annotations

import pandas as pd
import pytest

from backend import analytics
from backend.routers import command_center, data, inventory_domain, mlops, system
from backend.services import langsmith_tracing_service


class FakeStore:
    """100 days of data: A sells 10 every second day, B sells 50 a day, C never sells."""

    def __init__(self) -> None:
        self.days = pd.date_range("2024-01-01", periods=100, freq="D")
        self._products = pd.DataFrame({
            "product_id": ["A", "B", "C"],
            "product_name": ["Alpha", "Beta", "Gamma"],
            "category": ["X", "X", "Y"],
            "min_price": [10.0, 20.0, 5.0],
            "max_price": [10.0, 20.0, 5.0],
        })
        sales = [{"date": d, "product_id": "A", "qty": 10, "price": 10.0} for d in self.days[1::2]]
        sales += [{"date": d, "product_id": "B", "qty": 50, "price": 20.0} for d in self.days]
        self._sales_daily = pd.DataFrame(sales)
        self._sales_daily["revenue"] = self._sales_daily["qty"] * self._sales_daily["price"]
        self._inventory = pd.DataFrame([
            {"date": d, "product_id": pid, "stock": stock}
            for d in self.days for pid, stock in (("A", 1000), ("B", 100), ("C", 40))
        ])
        self._bom = pd.DataFrame({
            "product_id": ["A", "A", "B"], "material_id": ["M1", "M2", "M1"], "qty": [2, 1, 3],
        })
        self._raw_materials = pd.DataFrame({
            "material_id": ["M1", "M2"], "material_name": ["Steel", "Motor"],
            "unit_cost": [1.0, 4.0], "supplier_id": ["S1", "S2"],
        })
        self._suppliers = pd.DataFrame({
            "supplier_id": ["S1", "S2"], "supplier_name": ["Fast", "Slow"],
            "region": ["Upper", "Delta"], "lead_time_days": [3, 12], "reliability": [0.95, 0.80],
        })

    def __getattr__(self, name: str):
        frames = self.__dict__
        if f"_{name}" in frames:
            return lambda: frames[f"_{name}"].copy()
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda: pd.DataFrame()


@pytest.fixture
def store(monkeypatch):
    fake = FakeStore()
    for module in (command_center, data, inventory_domain, mlops, system):
        monkeypatch.setattr(module, "STORE", fake)
    return fake


def test_demand_is_per_calendar_day(store):
    mean, _ = analytics.daily_demand_stats(store, "A")
    assert mean == pytest.approx(5.0)  # 10 units every second day, not 10 a day
    assert analytics.daily_demand_stats(store, "C") == (0.0, 0.0)


def test_lead_time_waits_for_the_slowest_material(store):
    assert analytics.lead_time_days(store, "A") == 12
    assert analytics.lead_time_days(store, "B") == 3
    assert analytics.unit_cost(store, "A") == pytest.approx(2 * 1.0 + 1 * 4.0)


def test_reorder_point_counts_safety_stock_once(store):
    plan = analytics.reorder_plan(store, "B")
    assert plan.reorder_point == pytest.approx(plan.daily_demand * plan.lead_time + plan.safety_stock, abs=1)
    assert plan.target_stock == plan.reorder_point + plan.eoq
    assert plan.reorder_qty == plan.target_stock - plan.stock
    assert analytics.reorder_plan(store, "C").reorder_qty == 0


def test_every_page_agrees_on_stock_health(store):
    # B has 2 days left. A and C are fine.
    user: dict = {}
    summary = inventory_domain.list_inventory(user)["summary"]
    assert (summary["totalUnits"], summary["lowProducts"], summary["healthyProducts"]) == (1140, 1, 2)
    assert inventory_domain.inventory_summary(user)["total_inventory"] == 1140
    assert inventory_domain.inventory_health(user) == {
        "stockouts": 0, "low_stock": 1, "healthy": 2, "total": 3,
    }
    kpis = data.data_kpis(30, user)
    brief = command_center.command_center_dashboard(user)["morningBrief"]
    assert kpis["totalStock"] == 1140
    assert kpis["stockoutRisk"] == pytest.approx(33.3)
    assert brief["inventoryHealth"] == pytest.approx(66.7)
    assert (brief["warningCount"], brief["healthyCount"]) == (1, 2)


def test_kpis_cover_the_requested_period(store):
    kpis = data.data_kpis(30, {})
    assert kpis["totalDemand"] == 30 * 50 + 15 * 10
    assert kpis["revenue"] == 30 * 50 * 20 + 15 * 10 * 10
    assert kpis["inventoryTurnover"] == pytest.approx(1650 / 30 * 365 / 1140, abs=0.01)
    assert kpis["inventoryCost"] == pytest.approx(1000 * 6 + 100 * 3)
    assert kpis["overstockRisk"] == pytest.approx(33.3)  # A has 200 days


def test_a_stock_correction_dated_today_does_not_empty_the_kpis(store):
    before = data.data_kpis(30, {})
    correction = pd.DataFrame([{"date": pd.Timestamp("2026-06-01"), "product_id": "B", "stock": 900}])
    store._inventory = pd.concat([store._inventory, correction], ignore_index=True)
    after = data.data_kpis(30, {})
    assert after["totalDemand"] == before["totalDemand"] > 0
    assert after["totalStock"] == before["totalStock"] + 800
    assert after["stockoutRisk"] == 0
    assert command_center.command_center_dashboard({})["healthMetrics"][-3]["value"] == 100


def test_nothing_is_invented_when_the_model_was_never_measured(store, monkeypatch, tmp_path):
    monkeypatch.setattr(analytics, "MODELS_DIR", tmp_path)
    dashboard = command_center.command_center_dashboard({})
    assert dashboard["morningBrief"]["forecastAccuracy"] is None
    assert "accuracy" not in dashboard["morningBrief"]["executiveSummary"].lower()
    assert "hm-forecast" not in [m["id"] for m in dashboard["healthMetrics"]]
    assert data.data_kpis(30, {})["forecastAccuracy"] is None
    monkeypatch.setattr(mlops, "load_ml_model", lambda: None)
    metrics = mlops.mlops_metrics({})
    assert metrics["status"]["modelStatus"] == "unknown"
    assert metrics["status"]["inferenceLatencyMs"] is None
    assert metrics["modelAccuracy"] == metrics["retrainingHistory"] == []


def test_drift_reports_a_real_change_only(store):
    dates = pd.date_range("2022-01-01", periods=800, freq="D")
    price = pd.Series(10.0 + (pd.RangeIndex(800) % 7))
    store._sales_daily = pd.DataFrame({
        "date": dates, "product_id": "A", "qty": 20 + pd.RangeIndex(800) % 5, "price": price,
    })
    store._inventory = store._inventory.iloc[:0]
    steady = {d["feature"]: d for d in mlops._compute_drift()}
    assert {d["status"] for d in steady.values()} == {"healthy"}
    store._sales_daily.loc[store._sales_daily["date"] > dates[-1] - pd.Timedelta(days=90), "price"] *= 1.5
    changed = {d["feature"]: d for d in mlops._compute_drift()}
    assert changed["unit_price"]["status"] == "warning"
    assert changed["unit_price"]["p_value"] < 0.05
    assert changed["demand_qty"]["status"] == "healthy"


def test_agents_without_traces_show_no_activity():
    agents = langsmith_tracing_service._agent_list_without_data()
    assert agents
    for agent in agents:
        assert (agent["status"], agent["calls_last_24h"]) == ("idle", 0)
        assert agent["avg_latency_seconds"] is None and agent["last_seen"] is None


def test_forecast_chart_shows_days_without_sales(store, monkeypatch):
    from backend.routers import forecasting
    from backend.schemas.forecast import ForecastPredictRequest

    monkeypatch.setattr(forecasting, "STORE", store)
    monkeypatch.setattr(forecasting, "monthly_predictions", lambda *args, **kwargs: [])
    payload = ForecastPredictRequest(product_id="A", horizon_days=30)
    response = forecasting.predict_forecast(payload, {})
    actual = [point.actual for point in response.series if point.actual is not None]
    assert len(actual) == 30
    assert sum(actual) / 30 == pytest.approx(5.0)
    assert response.data_through == str(store.days[-1].date())
