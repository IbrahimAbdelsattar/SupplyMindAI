"""ABC (how much a product earns) and XYZ (how steady its demand is) classification."""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.globals import STORE

A_SHARE, B_SHARE = 0.80, 0.95  # cumulative share of revenue
X_VARIATION, Y_VARIATION = 0.5, 1.0  # standard deviation / mean of monthly demand
XYZ_MONTHS = 12


def _quantity_column(sales: pd.DataFrame) -> str:
    return "qty" if "qty" in sales.columns else "total_qty"


def _describe(product: dict[str, Any]) -> dict[str, str]:
    product_id = str(product["product_id"])
    return {
        "product_id": product_id,
        "product_name": str(product.get("product_name", product_id)),
        "category": str(product.get("category", "")),
    }


def abc_analysis() -> list[dict[str, Any]]:
    """Products by revenue: A earns the first 80%, B the next 15%, C the rest."""
    products, sales = STORE.products(), STORE.sales_daily()
    if products.empty:
        return []

    sold = pd.DataFrame({"units": pd.Series(dtype=float), "revenue": pd.Series(dtype=float)})
    if not sales.empty:
        by_product = sales.groupby(sales["product_id"].astype(str))
        sold = pd.DataFrame({"units": by_product[_quantity_column(sales)].sum()})
        sold["revenue"] = by_product["revenue"].sum() if "revenue" in sales.columns else float("nan")

    rows = []
    for product in products.to_dict("records"):
        row = _describe(product)
        units, revenue = sold.loc[row["product_id"]] if row["product_id"] in sold.index else (0.0, 0.0)
        if pd.isna(revenue):  # sales without revenue: value them at the middle of the price range
            prices = [float(product[k]) for k in ("min_price", "max_price") if not pd.isna(product.get(k, float("nan")))]
            revenue = units * (sum(prices) / len(prices) if prices else 0.0)
        rows.append({**row, "revenue": round(float(revenue), 2), "units_sold": int(units)})

    rows.sort(key=lambda row: -row["revenue"])
    total, running = sum(row["revenue"] for row in rows), 0.0
    for row in rows:
        # By the share reached before this product, so the one that crosses 80% is still an A;
        # otherwise a company living off a single product would have no A at all.
        before = running / total if total else 1.0
        running += row["revenue"]
        row["cumulative_pct"] = round(running / total * 100, 2) if total else 0.0
        row["tier"] = "C" if row["revenue"] <= 0 else "A" if before < A_SHARE else "B" if before < B_SHARE else "C"
    return rows


def xyz_analysis() -> list[dict[str, Any]]:
    """Products by how much monthly demand varies, over the last 12 complete months.

    X is steady, Y varies, Z is erratic. Products without sales in that time have no class.
    """
    products, sales = STORE.products(), STORE.sales_daily()
    if products.empty:
        return []

    monthly = pd.DataFrame()
    if not sales.empty:
        dates = pd.to_datetime(sales["date"])
        last_day = dates.max()
        last = last_day.to_period("M")
        if last_day.day < last.days_in_month:
            last -= 1  # a month still under way would look like a drop in demand
        months = pd.period_range(end=last, periods=XYZ_MONTHS, freq="M")
        monthly = (
            sales.assign(month=dates.dt.to_period("M"), product=sales["product_id"].astype(str))
            .pivot_table(index="month", columns="product", values=_quantity_column(sales), aggfunc="sum")
            .reindex(months)
            .fillna(0.0)
        )

    rows = []
    for product in products.to_dict("records"):
        row = _describe(product)
        demand = monthly[row["product_id"]] if row["product_id"] in monthly.columns else pd.Series(dtype=float)
        mean = float(demand.mean()) if len(demand) else 0.0
        variation = float(demand.std(ddof=0)) / mean if mean > 0 else None
        tier = None
        if variation is not None:
            tier = "X" if variation <= X_VARIATION else "Y" if variation <= Y_VARIATION else "Z"
        rows.append({
            **row,
            "avg_monthly_demand": round(mean, 1),
            "variation": None if variation is None else round(variation, 3),
            "tier": tier,
        })
    rows.sort(key=lambda row: (row["variation"] is None, row["variation"] or 0.0))
    return rows
