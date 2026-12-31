from __future__ import annotations

from backend.analytics import reorder_plan
from backend.globals import STORE


def calculate_optimization(product_id: str) -> dict:
    prods = STORE.products()
    if prods[prods["product_id"].astype(str) == product_id].empty:
        return {
            "product_id": product_id,
            "recommended_stock": 0,
            "reorder_point": 0,
            "optimal_quantity": 0,
            "message": f"Product {product_id} not found",
        }

    plan = reorder_plan(STORE, product_id)
    return {
        "product_id": product_id,
        "recommended_stock": plan.target_stock,
        "reorder_point": plan.reorder_point,
        "optimal_quantity": plan.reorder_qty,
        "safety_stock": plan.safety_stock,
        "lead_time": plan.lead_time,
        "current_stock": plan.stock,
        "message": "ok",
    }
