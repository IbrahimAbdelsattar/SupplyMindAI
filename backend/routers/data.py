from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.analytics import (
    OVERSTOCK_DAYS,
    demand_stats,
    inventory_health_pct,
    load_model_metrics,
    stock_positions,
    unit_cost,
)
from backend.dependencies import get_current_user
from backend.globals import STORE


router = APIRouter(prefix="/api/v1/data", tags=["data"])


@router.get("/products")
def data_products(user: dict = Depends(get_current_user)):
    try:
        return [
            {
                "id": p.product_id,
                "product_id": p.product_id,
                "name": p.product_name,
                "product_name": p.product_name,
                "category": p.category,
                "stock": p.stock,
                "dailyDemand": round(p.daily_demand, 2),
                "coverageDays": None if p.coverage_days is None else round(p.coverage_days, 1),
                "status": p.status,
            }
            for p in stock_positions(STORE.products(), STORE.inventory(), STORE.sales_daily())
        ]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/kpis")
def data_kpis(
    period_days: int = Query(90, ge=1, le=3650), user: dict = Depends(get_current_user)
):
    """Headline figures. Sales figures cover the last `period_days` days of recorded sales;
    stock figures describe the latest stock level of each product."""
    try:
        products = STORE.products()
        inventory = STORE.inventory()
        sales = STORE.sales_daily()
        positions = stock_positions(products, inventory, sales)

        units_sold, revenue, turnover, service_level = 0, 0.0, None, None
        data_through = None
        if not sales.empty:
            # Stock corrections are dated today, so sales decide where the data ends.
            end = pd.to_datetime(sales["date"]).max().normalize()
            start = end - pd.Timedelta(days=period_days - 1)
            data_through = str(end.date())
            window = sales[(sales["date"] >= start) & (sales["date"] < end + pd.Timedelta(days=1))]
            qty_col = "qty" if "qty" in window.columns else "total_qty"
            units_sold = int(window[qty_col].sum())
            if "revenue" in window.columns:
                revenue = float(window["revenue"].sum())

            days = inventory[(inventory["date"] >= start) & (inventory["date"] <= end)]
            if not days.empty:
                stock = pd.to_numeric(days["stock"], errors="coerce").fillna(0)
                average_stock = float(stock.groupby(days["date"]).sum().mean())
                service_level = round(float((stock > 0).mean()) * 100, 1)
                if average_stock > 0:
                    turnover = round(units_sold / period_days * 365 / average_stock, 2)

        total = len(positions)
        overstocked = sum(
            p.coverage_days is not None and p.coverage_days > OVERSTOCK_DAYS for p in positions
        )
        accuracy = load_model_metrics().get("accuracy_pct")
        return {
            "totalProducts": total,
            "totalStock": sum(max(0, p.stock) for p in positions),
            "activeAlerts": sum(p.status != "healthy" for p in positions),
            "forecastAccuracy": accuracy,
            "accuracy": accuracy,
            "inventoryTurnover": turnover,
            "serviceLevel": service_level,
            "totalSales": units_sold,
            "totalDemand": units_sold,
            # Material cost of the stock on hand; the data has no other cost.
            "inventoryCost": round(
                sum(max(0, p.stock) * unit_cost(STORE, p.product_id) for p in positions), 2
            ),
            # Share of products that are out or have under 5 days left.
            "stockoutRisk": round(100 - inventory_health_pct(positions), 1) if total else 0.0,
            # Share of products with more than 90 days of stock.
            "overstockRisk": round(overstocked / total * 100, 1) if total else 0.0,
            "revenue": round(revenue, 2),
            "dataThrough": data_through,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/heatmap")
def data_heatmap(user: dict = Depends(get_current_user)):
    """
    Returns product demand intensity data in a flat format suitable for
    a product × store heatmap grid.

    Response shape:
      { "stores": [{id, name}], "data": [{product, store, demand}] }

    Since the current dataset does not contain store-level granularity,
    a single virtual "All Stores" aggregate is returned. When store data
    becomes available, replace the hardcoded store with real ones.
    """
    try:
        sales = STORE.sales_daily()
        products = STORE.products()

        if sales.empty or products.empty:
            return {"stores": [], "data": []}

        # Build a map of product_id -> product_name
        name_map: dict[str, str] = {}
        for _, r in products.iterrows():
            pid = str(r["product_id"])
            name_map[pid] = str(r.get("product_name", pid))

        # Units sold per calendar day over the last 60 days of data
        means = demand_stats(sales)["mean"]
        product_demand = {pid: float(means.get(pid, 0.0)) for pid in name_map}

        # Build response — single virtual store since we lack store-level data
        stores = [{"id": "all", "name": "All Stores"}]
        data = [
            {"product": name_map[pid], "store": "All Stores", "demand": round(demand, 1)}
            for pid, demand in product_demand.items()
        ]

        return {"stores": stores, "data": data}

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
