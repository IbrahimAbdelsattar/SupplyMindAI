"""Shared supply-chain analytics used by API routes, services and agent tools.

Every page takes demand, stock health and reorder figures from here, so the same product
never shows two different numbers.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:
    from backend.globals import DataStore

LOGGER = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parents[1] / "ml_platform" / "models"

DEMAND_WINDOW_DAYS = 60
LOW_COVERAGE_DAYS = 5
OVERSTOCK_DAYS = 90
SERVICE_LEVEL_Z = 1.65  # about 95% of demand during the lead time is covered
ORDER_COST = 50.0
HOLDING_RATE = 0.2  # yearly holding cost as a share of unit cost
DEFAULT_LEAD_TIME = 7


# -----------------------------------------------------------------------------
# Demand
# -----------------------------------------------------------------------------
def _qty_column(sales: pd.DataFrame) -> str:
    return "qty" if "qty" in sales.columns else "total_qty"


def daily_demand(sales: pd.DataFrame, days: int, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Units sold per calendar day (rows) and product (columns); days without sales are 0.

    `sales` holds one row per transaction, so averaging its rows gives the size of an
    order, not demand per day. The window ends on the last day in the data, not today.
    """
    if sales.empty:
        return pd.DataFrame()
    dates = pd.to_datetime(sales["date"]).dt.normalize()
    end = dates.max() if end is None else pd.Timestamp(end).normalize()
    window = pd.date_range(end - pd.Timedelta(days=days - 1), end, freq="D")
    recent = (dates >= window[0]) & (dates <= end)
    qty = pd.to_numeric(sales.loc[recent, _qty_column(sales)], errors="coerce").fillna(0)
    totals = qty.groupby([dates[recent], sales.loc[recent, "product_id"].astype(str)]).sum()
    return totals.unstack(fill_value=0).reindex(window, fill_value=0)


def demand_stats(sales: pd.DataFrame, days: int = DEMAND_WINDOW_DAYS) -> pd.DataFrame:
    """Mean and standard deviation of daily demand, indexed by product."""
    daily = daily_demand(sales, days)
    return pd.DataFrame({"mean": daily.mean(), "std": daily.std(ddof=0)})


def daily_demand_stats(store: "DataStore", product_id: str) -> tuple[float, float]:
    sales = store.sales_daily()
    if sales.empty:
        return 0.0, 0.0
    end = pd.to_datetime(sales["date"]).max()
    sub = sales[sales["product_id"] == product_id]
    if sub.empty:
        return 0.0, 0.0
    daily = daily_demand(sub, DEMAND_WINDOW_DAYS, end)
    if daily.empty:
        return 0.0, 0.0
    return float(daily.iloc[:, 0].mean()), float(daily.iloc[:, 0].std(ddof=0))


# -----------------------------------------------------------------------------
# Stock
# -----------------------------------------------------------------------------
def latest_stock(inventory: pd.DataFrame) -> dict[str, int]:
    """Most recent stock level of each product."""
    if inventory.empty:
        return {}
    column = next((c for c in ("stock_level", "stock", "stockLevel") if c in inventory.columns), None)
    if column is None:
        return {}
    last = inventory.sort_values("date").groupby("product_id")[column].last()
    last = pd.to_numeric(last, errors="coerce").fillna(0)
    return {str(pid): int(value) for pid, value in last.items()}


def latest_inventory_level(store: "DataStore", product_id: str) -> int:
    inventory = store.inventory()
    return latest_stock(inventory[inventory["product_id"] == product_id]).get(product_id, 0)


@dataclass(frozen=True)
class StockPosition:
    product_id: str
    product_name: str
    category: str
    stock: int
    daily_demand: float

    @property
    def coverage_days(self) -> float | None:
        """Days the stock lasts at the current rate; None when nothing is being sold."""
        return self.stock / self.daily_demand if self.daily_demand > 0 else None

    @property
    def status(self) -> str:
        """`out`, `low` (under 5 days left) or `healthy`: the one definition for all pages."""
        if self.stock <= 0:
            return "out"
        coverage = self.coverage_days
        return "low" if coverage is not None and coverage < LOW_COVERAGE_DAYS else "healthy"


def stock_positions(
    products: pd.DataFrame, inventory: pd.DataFrame, sales: pd.DataFrame
) -> list[StockPosition]:
    if products.empty:
        return []
    demand = demand_stats(sales)["mean"].to_dict()
    stock = latest_stock(inventory)
    positions = []
    for _, row in products.iterrows():
        pid = str(row["product_id"])
        positions.append(StockPosition(
            product_id=pid,
            product_name=str(row.get("product_name", pid)),
            category=str(row.get("category", "")),
            stock=stock.get(pid, 0),
            daily_demand=float(demand.get(pid, 0.0)),
        ))
    return positions


def inventory_health_pct(positions: list[StockPosition]) -> float:
    healthy = sum(p.status == "healthy" for p in positions)
    return round(healthy / len(positions) * 100, 1) if positions else 0.0


def risk_level(days_of_supply: float) -> str:
    if days_of_supply < LOW_COVERAGE_DAYS:
        return "high"
    if days_of_supply < 10:
        return "medium"
    return "low"


# -----------------------------------------------------------------------------
# Supply and reordering
# -----------------------------------------------------------------------------
def _supply(store: "DataStore", product_id: str) -> pd.DataFrame:
    """Bill of materials of one product with each material's cost and supplier."""
    bom = store.bom()
    return (
        bom[bom["product_id"] == product_id]
        .merge(store.raw_materials(), on="material_id", how="left")
        .merge(store.suppliers(), on="supplier_id", how="left")
    )


def lead_time_days(store: "DataStore", product_id: str) -> int:
    """Longest supplier lead time in the bill of materials.

    Materials are ordered together and assembly needs all of them, so the slowest one
    sets the date.
    """
    try:
        times = pd.to_numeric(_supply(store, product_id)["lead_time_days"], errors="coerce").dropna()
    except (FileNotFoundError, KeyError) as exc:
        LOGGER.warning("Lead time unavailable for %s: %s", product_id, exc)
        return DEFAULT_LEAD_TIME
    return max(1, int(round(times.max()))) if len(times) else DEFAULT_LEAD_TIME


def unit_cost(store: "DataStore", product_id: str) -> float:
    """Material cost of one unit from the bill of materials; 0 when unknown."""
    try:
        parts = _supply(store, product_id)
        return float((parts["qty"] * parts["unit_cost"]).sum())
    except (FileNotFoundError, KeyError) as exc:
        LOGGER.warning("Unit cost unavailable for %s: %s", product_id, exc)
        return 0.0


def supplier_info(store: "DataStore", product_id: str) -> dict[str, Any]:
    """Most reliable supplier of the product, and the delay risk of its weakest one."""
    unknown = {"name": "Unknown", "reliability": 0.0, "delay_risk": "unknown"}
    try:
        parts = _supply(store, product_id).dropna(subset=["reliability"])
    except (FileNotFoundError, KeyError):
        return unknown
    if parts.empty:
        return unknown
    best = parts.loc[parts["reliability"].idxmax()]
    weakest = float(parts["reliability"].min())
    return {
        "name": str(best["supplier_name"]),
        "reliability": float(best["reliability"]),
        "delay_risk": "high" if weakest < 0.75 else "medium" if weakest < 0.85 else "low",
    }


def safety_stock(demand_std: float, lead_time: int, z: float = SERVICE_LEVEL_Z) -> int:
    return int(round(z * demand_std * (lead_time ** 0.5)))


def economic_order_quantity(daily_mean: float, cost: float) -> int:
    """Order size that balances ordering cost against the cost of holding stock."""
    if daily_mean <= 0:
        return 0
    holding = max(1.0, HOLDING_RATE * cost)
    return int(round((2 * daily_mean * 365 * ORDER_COST / holding) ** 0.5))


@dataclass(frozen=True)
class ReorderPlan:
    stock: int
    daily_demand: float
    lead_time: int
    safety_stock: int
    reorder_point: int  # demand during the lead time plus safety stock
    eoq: int
    target_stock: int  # level to refill to: reorder point plus one economic order
    reorder_qty: int  # 0 while the stock is above the reorder point
    unit_cost: float
    excess_holding_cost: float  # yearly cost of holding stock above the target

    @property
    def coverage_days(self) -> float:
        return self.stock / self.daily_demand if self.daily_demand > 0 else 0.0

    @property
    def risk(self) -> str:
        if self.daily_demand <= 0:
            return "high" if self.stock <= 0 else "low"
        return risk_level(self.coverage_days)


def reorder_plan(store: "DataStore", product_id: str) -> ReorderPlan:
    mean, std = daily_demand_stats(store, product_id)
    lead_time = lead_time_days(store, product_id)
    safety = safety_stock(std, lead_time)
    point = int(round(mean * lead_time + safety))
    cost = unit_cost(store, product_id)
    eoq = economic_order_quantity(mean, cost)
    target = point + eoq
    stock = latest_inventory_level(store, product_id)
    return ReorderPlan(
        stock=stock,
        daily_demand=mean,
        lead_time=lead_time,
        safety_stock=safety,
        reorder_point=point,
        eoq=eoq,
        target_stock=target,
        reorder_qty=max(0, target - stock) if stock <= point else 0,
        unit_cost=cost,
        excess_holding_cost=round(max(0, stock - target) * cost * HOLDING_RATE, 2) if mean > 0 else 0.0,
    )


def inventory_analysis_text(store: "DataStore", product_id: str) -> str:
    prods = store.products()
    row = prods[prods["product_id"].astype(str) == product_id]
    pname = str(row.iloc[0]["product_name"]) if not row.empty else product_id
    plan = reorder_plan(store, product_id)
    return (
        f"Inventory Analysis for {pname} ({product_id}):\n"
        f"- Current Stock: {plan.stock}\n"
        f"- Average Daily Demand: {plan.daily_demand:.1f}\n"
        f"- Reorder Point: {plan.reorder_point}\n"
        f"- Recommended Order Qty: {plan.reorder_qty}\n"
        f"- Safety Stock: {plan.safety_stock}\n"
        f"- Stock Risk Level: {plan.risk}\n"
        f"- Supplier Lead Time: {plan.lead_time} days\n"
        f"- Days of Supply: {plan.coverage_days:.1f}\n"
    )


# -----------------------------------------------------------------------------
# Forecast model metrics
# -----------------------------------------------------------------------------
def load_model_metrics() -> dict[str, Any]:
    """Backtest results saved by the last training run; empty when there are none.

    Files without a `baseline` come from the old pipeline, whose accuracy was measured on
    features that already contained the answer, so they are not shown.
    """
    path = MODELS_DIR / "model_metrics.json"
    try:
        metrics = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return metrics if isinstance(metrics, dict) and "baseline" in metrics else {}


def model_status(metrics: dict[str, Any]) -> str:
    """Compare the model with simply repeating last month, not with a fixed percentage.

    How accurate a forecast can be depends on how erratic the sales are; whether it is
    worth using depends on beating the simplest alternative.
    """
    accuracy = metrics.get("accuracy_pct")
    baseline = (metrics.get("baseline") or {}).get("accuracy_pct")
    if accuracy is None or baseline is None:
        return "unknown"
    return "healthy" if accuracy > baseline else "degraded"
