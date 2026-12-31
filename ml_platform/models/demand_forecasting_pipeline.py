"""Monthly demand forecasting: leak-free features, rolling-origin backtest, model selection.

How a forecast is produced
--------------------------
1. Sales are summed per product and calendar month (months without sales count as 0).
2. Several candidate methods are replayed over the past: for every past month the
   candidates see only the months before it and predict what follows.
3. The candidate with the lowest error in the *selection* window is used. Its accuracy
   is then reported on a later *test* window that played no part in the choice.
4. The chosen method forecasts the coming months. Confidence and ranges come from the
   errors measured in step 2, not from a formula.

Every feature describes months strictly before the month being predicted, and the same
function (`make_features`) builds them for training, backtesting and forecasting.

Run `python demand_forecasting_pipeline.py` to train and write the output files.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import dataclass, field
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

try:
    import shap

    HAS_SHAP = True
except ImportError:
    HAS_SHAP = False

LOGGER = logging.getLogger(__name__)

MODELS_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.abspath(os.path.join(MODELS_DIR, "..", "..", "data"))

MODEL_OUT = os.path.join(MODELS_DIR, "demand_model_pipeline.pkl")
FUTURE_OUT = os.path.join(MODELS_DIR, "future_forecast.csv")
SHAP_OUT = os.path.join(MODELS_DIR, "shap_summary.csv")
METRICS_OUT = os.path.join(MODELS_DIR, "model_metrics.json")

ARTIFACT_FORMAT = 2

MIN_HISTORY = 12  # months a product needs before XGBoost can learn from it
MIN_TRAIN = 24  # months of history before the first backtest forecast
TEST_MONTHS = 12  # most recent months, held back for the reported accuracy
HEADLINE_HORIZON = 3  # accuracy is reported for forecasts 1-3 months ahead
HORIZON_BUCKETS = ((1, 3), (4, 6), (7, 12), (13, 24), (25, 36))
MAX_HORIZON = HORIZON_BUCKETS[-1][1]

NAIVE = "last_month"  # reference only: "next month equals this month"
# Order matters on ties: the simpler method wins.
CANDIDATES = ("product_average", "seasonal_average", "blend", "xgboost")
USES_XGBOOST = {"blend", "xgboost"}

FEATURE_COLS = [
    "month", "month_sin", "month_cos",
    "lag_1", "lag_2", "lag_3", "lag_12",
    "mean_3", "mean_6", "mean_12", "std_12",
    "level",
]

FORECAST_COLUMNS = [
    "product_id", "period", "predicted_demand", "confidence_level", "demand_trend",
    "current_stock", "stock_risk_level", "recommended_order_qty", "supplier_score",
    "best_supplier", "lead_time_days", "delay_risk", "avg_delay", "profit_margin",
    "revenue_forecast", "demand_low", "demand_high",
]


# =============================================================================
# DATA
# =============================================================================
@dataclass
class History:
    """Monthly demand of one product, from its first sale to the last complete month."""

    start: pd.Period
    demand: np.ndarray

    @property
    def end(self) -> pd.Period:
        return self.start + len(self.demand) - 1


def _read(name: str, **kwargs) -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, name), **kwargs)


def load_sales() -> pd.DataFrame:
    sales = _read("sales_daily.csv", parse_dates=["date"])
    sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0)
    return sales.dropna(subset=["date"])


def monthly_histories(sales: pd.DataFrame) -> dict[str, History]:
    """Total demand per product and calendar month; months without sales are 0.

    A final month that is still in progress is dropped, because a partial total would
    look like a collapse in demand.
    """
    if sales.empty:
        return {}
    last_day = sales["date"].max()
    last = last_day.to_period("M")
    if last_day.day < last.days_in_month - 2:
        last -= 1

    periods = sales["date"].dt.to_period("M")
    totals = sales.groupby([sales["product_id"].astype(str), periods])["qty"].sum()
    histories = {}
    for product_id in totals.index.get_level_values(0).unique():
        series = totals.loc[product_id]
        start = series.index.min()
        if start > last:
            continue
        full = series.reindex(pd.period_range(start, last, freq="M"), fill_value=0)
        histories[str(product_id)] = History(start, full.to_numpy(dtype=float))
    return histories


def product_facts(sales: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Stock, price, margin and supply facts per product, straight from the data files."""
    inventory = _read("inventory.csv", parse_dates=["date"]).sort_values("date")
    stock = inventory.groupby("product_id")["stock"].last()

    supply = (
        _read("bom.csv")
        .merge(_read("raw_materials.csv"), on="material_id", how="left")
        .merge(_read("suppliers.csv"), on="supplier_id", how="left")
    )
    supply["cost"] = supply["qty"] * supply["unit_cost"]

    recent = sales[sales["date"] > sales["date"].max() - pd.DateOffset(months=12)]
    totals = recent.groupby("product_id")[["qty", "revenue"]].sum()

    facts = {}
    for product_id in sales["product_id"].astype(str).unique():
        parts = supply[supply["product_id"] == product_id].dropna(subset=["lead_time_days"])
        cost = float(parts["cost"].sum())
        price = 0.0
        if product_id in totals.index and totals.at[product_id, "qty"] > 0:
            price = float(totals.at[product_id, "revenue"] / totals.at[product_id, "qty"])

        fact = {
            "current_stock": max(0, int(stock.get(product_id, 0))),
            "price": price,
            "profit_margin": round((1 - cost / price) * 100, 2) if price > 0 else 0.0,
            "best_supplier": "Unknown",
            "supplier_score": 0.0,
            "lead_time_days": 0.0,
            "delay_risk": "unknown",
            "avg_delay": 0.0,
        }
        if not parts.empty:
            best = parts.loc[parts["reliability"].idxmax()]
            weakest = float(parts["reliability"].min())
            # Assembly waits for the slowest material, so the longest lead time counts.
            fact.update(
                best_supplier=str(best["supplier_name"]),
                supplier_score=round(float(best["reliability"]) * 100, 2),
                lead_time_days=float(parts["lead_time_days"].max()),
                delay_risk="high" if weakest < 0.75 else "medium" if weakest < 0.85 else "low",
                # The data has no delivery dates. This is the expected slip implied by
                # each supplier's reliability score, for the worst material.
                avg_delay=round(
                    float((parts["lead_time_days"] * (1 - parts["reliability"])).max()), 2
                ),
            )
        facts[product_id] = fact
    return facts


# =============================================================================
# FEATURES
# =============================================================================
def make_features(history: np.ndarray, month: int) -> list[float]:
    """Features for predicting the month right after `history`.

    `history` must end with the month before the target. Demand features are relative to
    the product's own average so that products of different size share one model.
    """
    level = float(np.mean(history))
    scale = level if level > 0 else 1.0
    lag_12 = history[-12] if len(history) >= 12 else level
    return [
        month,
        np.sin(2 * np.pi * month / 12),
        np.cos(2 * np.pi * month / 12),
        history[-1] / scale,
        history[-2] / scale if len(history) >= 2 else 1.0,
        history[-3] / scale if len(history) >= 3 else 1.0,
        lag_12 / scale,
        np.mean(history[-3:]) / scale,
        np.mean(history[-6:]) / scale,
        np.mean(history[-12:]) / scale,
        np.std(history[-12:]) / scale,
        level,
    ]


def training_table(histories: dict[str, History]) -> tuple[pd.DataFrame, np.ndarray]:
    """One row per product and month; the target is demand relative to the past average."""
    rows, targets = [], []
    for _, item in sorted(histories.items()):
        for i in range(MIN_HISTORY, len(item.demand)):
            past = item.demand[:i]
            level = float(np.mean(past))
            if level <= 0:
                continue
            rows.append(make_features(past, (item.start + i).month))
            targets.append(item.demand[i] / level)
    return pd.DataFrame(rows, columns=FEATURE_COLS), np.array(targets, dtype=float)


# =============================================================================
# CANDIDATE METHODS
# =============================================================================
@dataclass
class Fitted:
    """What the candidate methods learn from the histories they are allowed to see."""

    booster: Any = None
    season: dict[int, float] = field(default_factory=dict)


def fit_candidates(histories: dict[str, History], *, with_booster: bool = True) -> Fitted:
    features, target = training_table(histories)
    booster = None
    if with_booster and len(features) >= 24:
        # Small, strongly regularised trees and a fixed size: there are only a few hundred
        # rows, and no early stopping means no peeking at later months.
        booster = xgb.XGBRegressor(
            n_estimators=120,
            learning_rate=0.04,
            max_depth=2,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=10,
            reg_lambda=10,
            random_state=42,
        )
        booster.fit(features, target)

    by_month: dict[int, list[float]] = {}
    for item in histories.values():
        level = float(np.mean(item.demand)) if len(item.demand) else 0.0
        if level <= 0:
            continue
        for i, value in enumerate(item.demand):
            by_month.setdefault((item.start + i).month, []).append(value / level)
    # Halfway between "no season" and the observed pattern, since a few years of data
    # exaggerate month-to-month differences.
    season = {m: 1 + 0.5 * (float(np.mean(v)) - 1) for m, v in by_month.items()}
    return Fitted(booster, season)


def _xgboost_paths(items: list[History], steps: int, fitted: Fitted) -> list[np.ndarray]:
    """Month by month, feeding each prediction back in as history for the next one."""
    histories = [list(item.demand) for item in items]
    for _ in range(steps):
        rows = [
            make_features(np.array(h), (item.start + len(h)).month)
            for h, item in zip(histories, items)
        ]
        ratios = fitted.booster.predict(pd.DataFrame(rows, columns=FEATURE_COLS))
        for h, ratio in zip(histories, ratios):
            h.append(max(0.0, float(ratio)) * float(np.mean(h)))
    return [np.array(h[len(item.demand):]) for h, item in zip(histories, items)]


def predict_paths(
    method: str, items: list[History], steps: int, fitted: Fitted
) -> list[np.ndarray]:
    """Forecast the `steps` months after each history with one method."""
    if not items:
        return []
    if method == NAIVE:
        return [np.full(steps, item.demand[-1]) for item in items]
    averages = [np.full(steps, float(np.mean(item.demand))) for item in items]
    if method == "product_average":
        return averages
    if method == "seasonal_average":
        return [
            avg * [fitted.season.get((item.end + s).month, 1.0) for s in range(1, steps + 1)]
            for avg, item in zip(averages, items)
        ]
    if method in USES_XGBOOST:
        if fitted.booster is None:
            return averages
        paths = _xgboost_paths(items, steps, fitted)
        if method == "xgboost":
            return paths
        return [(avg + path) / 2 for avg, path in zip(averages, paths)]
    raise ValueError(f"Unknown forecasting method: {method}")


# =============================================================================
# BACKTEST
# =============================================================================
def backtest(histories: dict[str, History]) -> pd.DataFrame:
    """Replay the past: forecast from every month using only the months before it."""
    if not histories:
        return pd.DataFrame(columns=["method", "product_id", "period", "horizon", "actual", "predicted"])
    first = min(item.start for item in histories.values())
    last = max(item.end for item in histories.values())
    records = []
    for origin in pd.period_range(first + MIN_TRAIN - 1, last - 1, freq="M"):
        visible = {
            pid: History(item.start, item.demand[: origin.ordinal - item.start.ordinal + 1])
            for pid, item in histories.items()
            if origin.ordinal - item.start.ordinal + 1 >= MIN_HISTORY
        }
        if not visible:
            continue
        fitted = fit_candidates(visible)
        steps = min(MAX_HORIZON, last.ordinal - origin.ordinal)
        ids, items = list(visible), list(visible.values())
        for method in (NAIVE, *CANDIDATES):
            for pid, path in zip(ids, predict_paths(method, items, steps, fitted)):
                seen = len(visible[pid].demand)
                actual = histories[pid].demand[seen: seen + steps]
                for h, (real, guess) in enumerate(zip(actual, path), start=1):
                    records.append((method, pid, origin + h, h, real, guess))
    return pd.DataFrame(
        records, columns=["method", "product_id", "period", "horizon", "actual", "predicted"]
    )


def wape(rows: pd.DataFrame) -> float | None:
    """Sum of absolute errors divided by sum of actual demand."""
    total = float(rows["actual"].sum())
    if rows.empty or total <= 0:
        return None
    return float((rows["actual"] - rows["predicted"]).abs().sum() / total)


def accuracy(error: float | None) -> float | None:
    return None if error is None else round(max(0.0, 1 - error) * 100, 2)


@dataclass
class Evaluation:
    method: str
    metrics: dict[str, Any]
    product_wape: dict[str, float]
    product_rmse: dict[str, float]
    product_range: dict[str, tuple[float, float]]
    horizon_factor: list[tuple[int, int, float]]


def evaluate(results: pd.DataFrame, data_through: pd.Period) -> Evaluation:
    """Choose a method on the older months, then measure it on the newest ones."""
    near = results[results["horizon"] <= HEADLINE_HORIZON]
    test_from = data_through - TEST_MONTHS + 1
    selection = near[near["period"] < test_from]
    test = near[near["period"] >= test_from]

    scores = {m: wape(selection[selection["method"] == m]) for m in CANDIDATES}
    known = {m: s for m, s in scores.items() if s is not None}
    method = min(known, key=known.get) if known else CANDIDATES[0]

    chosen = results[results["method"] == method]
    chosen_near = chosen[chosen["horizon"] <= HEADLINE_HORIZON]
    chosen_test = test[test["method"] == method]
    test_wape = wape(chosen_test)
    naive_wape = wape(test[test["method"] == NAIVE])
    errors = chosen_test["actual"] - chosen_test["predicted"]

    # Error growth with distance. It never shrinks: a forecast further out cannot be
    # treated as more certain because of a lucky sample.
    base = wape(chosen_near)
    factors, horizons, factor = [], [], 1.0
    for low, high in HORIZON_BUCKETS:
        error = wape(chosen[chosen["horizon"].between(low, high)])
        if error is None or not base:
            break
        reach = min(high, int(chosen["horizon"].max()))
        factor = max(factor, error / base)
        factors.append((low, reach, factor))
        horizons.append({"from": low, "to": reach, "accuracy_pct": accuracy(error)})

    product_wape, product_rmse, product_range = {}, {}, {}
    for pid, rows in chosen_near.groupby("product_id"):
        error = wape(rows)
        if error is None:
            continue
        product_wape[pid] = error
        product_rmse[pid] = float(np.sqrt(((rows["actual"] - rows["predicted"]) ** 2).mean()))
        ratio = rows["actual"] / rows["predicted"].where(rows["predicted"] > 0)
        if ratio.notna().any():
            product_range[pid] = (float(ratio.quantile(0.1)), float(ratio.quantile(0.9)))

    history = []
    for period, rows in near.groupby("period"):
        history.append({
            "period": str(period),
            "accuracy_pct": accuracy(wape(rows[rows["method"] == method])),
            "baseline_accuracy_pct": accuracy(wape(rows[rows["method"] == NAIVE])),
            "in_test": bool(period >= test_from),
        })

    def _round(value: float | None, digits: int) -> float | None:
        return None if value is None or not np.isfinite(value) else round(float(value), digits)

    metrics = {
        "trained_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
        "method": method,
        "data_through": str(data_through),
        "horizon_months": HEADLINE_HORIZON,
        "wape": _round(test_wape, 4),
        "accuracy_pct": accuracy(test_wape),
        "mae": _round(errors.abs().mean(), 2) if len(errors) else None,
        "rmse": _round(np.sqrt((errors ** 2).mean()), 2) if len(errors) else None,
        "bias_pct": _round(-errors.sum() / chosen_test["actual"].sum() * 100, 2) if test_wape is not None else None,
        "baseline": {
            "method": NAIVE,
            "wape": _round(naive_wape, 4),
            "accuracy_pct": accuracy(naive_wape),
        },
        "test_from": str(test_from),
        "test_rows": int(len(chosen_test)),
        "selection_rows": int(len(selection[selection["method"] == method])),
        "candidates": [
            {
                "method": m,
                "selection_wape": _round(scores[m], 4),
                "test_wape": _round(wape(test[test["method"] == m]), 4),
            }
            for m in CANDIDATES
        ],
        "accuracy_by_horizon": horizons,
        "backtest": history,
    }
    return Evaluation(method, metrics, product_wape, product_rmse, product_range, factors)


# =============================================================================
# FORECAST
# =============================================================================
def demand_trend(demand: np.ndarray) -> str:
    """Direction of the last 12 months, or "stable" when it is within normal noise."""
    recent = demand[-12:]
    n = len(recent)
    if n < 6 or np.std(recent) == 0:
        return "stable"
    x = np.arange(n) - (n - 1) / 2
    slope = float((x * recent).sum() / (x ** 2).sum())
    residual = recent - recent.mean() - slope * x
    error = float(np.sqrt((residual ** 2).sum() / (n - 2) / (x ** 2).sum()))
    if abs(slope) <= 2 * error:
        return "stable"
    return "increasing" if slope > 0 else "decreasing"


def _write_atomic(path: str, write: Callable[[str], None]) -> None:
    """Write next to the target and swap, so readers never see a half-written file."""
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    os.close(handle)
    try:
        write(temporary)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class ForecastModel:
    """Train once with `fit()` or restore with `load()`, then call `predict()`.

    Predictions never write files; call `save_forecast()` to publish `future_forecast.csv`.
    """

    def __init__(self) -> None:
        self.method: str = CANDIDATES[0]
        self.metrics: dict[str, Any] = {}
        self._evaluation: Evaluation | None = None
        self._fitted = Fitted()
        self._histories: dict[str, History] = {}
        self._facts: dict[str, dict[str, Any]] = {}
        self._is_ready = False

    @property
    def products(self) -> list[str]:
        return sorted(self._histories)

    def _load_data(self) -> None:
        sales = load_sales()
        self._histories = monthly_histories(sales)
        if not self._histories:
            raise RuntimeError("There is no complete month of sales to learn from")
        self._facts = product_facts(sales)

    # ── Train ────────────────────────────────────────────────────────────────
    def fit(self) -> "ForecastModel":
        """Backtest all methods, keep the best one, refit on all data and save."""
        self._load_data()
        data_through = max(item.end for item in self._histories.values())
        LOGGER.info("Backtesting %d products through %s", len(self._histories), data_through)
        self._evaluation = evaluate(backtest(self._histories), data_through)
        self.method = self._evaluation.method
        self.metrics = self._evaluation.metrics
        self._fitted = fit_candidates(self._histories)
        self._is_ready = True

        artifact = {
            "format": ARTIFACT_FORMAT,
            "evaluation": self._evaluation,
            "fitted": self._fitted,
        }
        _write_atomic(MODEL_OUT, lambda path: joblib.dump(artifact, path))
        text = json.dumps(self.metrics, indent=2) + "\n"

        def _write_metrics(path: str) -> None:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)

        _write_atomic(METRICS_OUT, _write_metrics)
        self._save_shap()
        LOGGER.info(
            "Using %s: accuracy %s%% on the last %d months (repeating last month: %s%%)",
            self.method, self.metrics["accuracy_pct"], TEST_MONTHS,
            self.metrics["baseline"]["accuracy_pct"],
        )
        return self

    # ── Load ─────────────────────────────────────────────────────────────────
    @classmethod
    def load(cls, path: str | None = None) -> "ForecastModel":
        """Restore a trained model and read the current sales and stock files."""
        artifact = joblib.load(path or MODEL_OUT)
        if not isinstance(artifact, dict) or artifact.get("format") != ARTIFACT_FORMAT:
            raise RuntimeError("The saved model was made by an older pipeline; retrain it")
        obj = cls()
        obj._load_data()
        obj._evaluation = artifact["evaluation"]
        obj._fitted = artifact["fitted"]
        obj.method = obj._evaluation.method
        obj.metrics = obj._evaluation.metrics
        obj._is_ready = True
        return obj

    # ── Predict ──────────────────────────────────────────────────────────────
    def confidence(self, product_id: str, horizon: int) -> float | None:
        """Backtested accuracy for this product at this distance; None if never measured."""
        error = self._evaluation.product_wape.get(product_id) if self._evaluation else None
        if error is None:
            return None
        for low, high, factor in self._evaluation.horizon_factor:
            if low <= horizon <= high:
                return round(max(0.0, 1 - error * factor) * 100, 1)
        return None

    def predict(
        self, product_id: str, n_months: int = 3, *, start_period: pd.Period | None = None
    ) -> pd.DataFrame:
        """Forecast one product. Starts after the last month of data unless told otherwise."""
        self._check_ready()
        if product_id not in self._histories:
            raise ValueError(
                f"Product '{product_id}' has no sales history. Available products: {self.products}"
            )
        item = self._histories[product_id]
        facts = self._facts[product_id]
        first = 1
        if start_period is not None:
            first = max(1, start_period.ordinal - item.end.ordinal)
        steps = first + max(1, n_months) - 1
        path = predict_paths(self.method, [item], steps, self._fitted)[0]

        evaluation = self._evaluation
        low_ratio, high_ratio = evaluation.product_range.get(product_id, (None, None))
        safety = 1.65 * evaluation.product_rmse.get(product_id, float(np.std(item.demand[-12:])))
        trend = demand_trend(item.demand)

        rows = []
        available = float(facts["current_stock"])
        for step in range(first, steps + 1):
            demand = int(round(float(path[step - 1])))
            period = item.end + step
            coverage = available / (demand / period.days_in_month) if demand > 0 else np.inf
            order = max(0, int(round(demand + safety - available)))
            confidence = self.confidence(product_id, step)
            rows.append({
                "product_id": product_id,
                "period": str(period),
                "predicted_demand": demand,
                "confidence_level": confidence,
                "demand_trend": trend,
                "current_stock": facts["current_stock"],
                "stock_risk_level": "high" if coverage < 5 else "medium" if coverage < 10 else "low",
                "recommended_order_qty": order,
                "supplier_score": facts["supplier_score"],
                "best_supplier": facts["best_supplier"],
                "lead_time_days": facts["lead_time_days"],
                "delay_risk": facts["delay_risk"],
                "avg_delay": facts["avg_delay"],
                "profit_margin": facts["profit_margin"],
                "revenue_forecast": round(demand * facts["price"], 2),
                # Eight out of ten backtested months fell inside this range.
                "demand_low": None if low_ratio is None or confidence is None else int(round(demand * min(1.0, low_ratio))),
                "demand_high": None if high_ratio is None or confidence is None else int(round(demand * max(1.0, high_ratio))),
            })
            # Stock left for the next month, assuming this month's order arrives.
            available = max(0.0, available + order - demand)
        return pd.DataFrame(rows, columns=FORECAST_COLUMNS)

    def predict_all(
        self, n_months: int = 3, *, start_period: pd.Period | None = None
    ) -> pd.DataFrame:
        """Forecast every product that has sales history."""
        self._check_ready()
        return pd.concat(
            [self.predict(pid, n_months, start_period=start_period) for pid in self.products],
            ignore_index=True,
        )

    def save_forecast(self, n_months: int = 3) -> pd.DataFrame:
        """Forecast every product and publish the result as `future_forecast.csv`."""
        forecast = self.predict_all(n_months)
        _write_atomic(FUTURE_OUT, lambda path: forecast.to_csv(path, index=False))
        return forecast

    # ── Explain ──────────────────────────────────────────────────────────────
    def get_shap_values(self, product_id: str | None = None) -> pd.DataFrame:
        """Feature influence on the forecast, or an empty table when XGBoost is not in use.

        The averages have no learned features, so there is nothing to attribute.
        """
        self._check_ready()
        if self.method not in USES_XGBOOST:
            return pd.DataFrame(columns=["feature", "importance", "direction"])
        return self._shap_table(product_id)

    def _shap_table(self, product_id: str | None = None) -> pd.DataFrame:
        empty = pd.DataFrame(columns=["feature", "importance", "direction"])
        if not HAS_SHAP or self._fitted.booster is None:
            return empty
        histories = self._histories
        if product_id is not None:
            histories = {k: v for k, v in histories.items() if k == product_id}
        features, _ = training_table(histories)
        if features.empty:
            return empty
        try:
            values = shap.TreeExplainer(self._fitted.booster).shap_values(features)
        except Exception as exc:
            LOGGER.warning("SHAP failed: %s", exc)
            return empty
        directions = []
        for i, name in enumerate(FEATURE_COLS):
            column = features[name].to_numpy(dtype=float)
            # Does a higher feature value push the forecast up or down?
            moves_together = float(((column - column.mean()) * values[:, i]).sum())
            directions.append("positive" if moves_together >= 0 else "negative")
        return (
            pd.DataFrame({
                "feature": FEATURE_COLS,
                "importance": np.abs(values).mean(axis=0),
                "direction": directions,
            })
            .sort_values("importance", ascending=False)
            .reset_index(drop=True)
        )

    def _save_shap(self) -> None:
        table = self._shap_table()
        if not table.empty:
            _write_atomic(SHAP_OUT, lambda path: table.to_csv(path, index=False))

    def _check_ready(self) -> None:
        if not self._is_ready:
            raise RuntimeError("Model is not ready. Call fit() or ForecastModel.load() first.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Pickle the classes under their package name so that the backend can load them.
    import sys

    sys.path.insert(0, os.path.abspath(os.path.join(MODELS_DIR, "..", "..")))
    from ml_platform.models.demand_forecasting_pipeline import ForecastModel as Model

    model = Model().fit()
    print(model.save_forecast(n_months=3).to_string(index=False))
    print(json.dumps({k: v for k, v in model.metrics.items() if k != "backtest"}, indent=2))
