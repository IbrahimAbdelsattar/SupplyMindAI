from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

from backend.dependencies import _get_current_user, require_permission
from backend.auth.rbac import Permission
from backend.globals import DATA_DIR, PROJECT_ROOT, STORE
from backend.routers.materials import router as materials_router
from backend.analytics import LOW_COVERAGE_DAYS, latest_stock, reorder_plan, stock_positions


router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"])
router.include_router(materials_router)

INVENTORY_REPORTS_DIR = PROJECT_ROOT / "reports" / "inventory"
os.makedirs(INVENTORY_REPORTS_DIR, exist_ok=True)
LOGGER = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# GET /products — list products from products.csv
# ---------------------------------------------------------------------------
@router.get("/products")
def list_products(user: dict = Depends(_get_current_user)) -> dict[str, Any]:
    try:
        prods = STORE.products()
        # Derive unit_cost from min_price when not present
        if "unit_cost" not in prods.columns:
            prods["unit_cost"] = prods.get("min_price", 0)
        items = prods.fillna("").to_dict(orient="records")
        return {"items": items, "total": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# GET / — list all inventory items with product info
# ---------------------------------------------------------------------------
@router.get("/")
def list_inventory(user: dict = Depends(_get_current_user)) -> dict[str, Any]:
    try:
        inv = STORE.inventory()
        prods = STORE.products()
        merged = inv.merge(prods, on="product_id", how="left", suffixes=("", "_prod"))
        items = merged.fillna("").to_dict(orient="records")
        positions = stock_positions(prods, inv, STORE.sales_daily())
        statuses = [p.status for p in positions]
        total_products = len(positions)
        total_units = sum(p.stock for p in positions)
        critical_count = statuses.count("out")
        low_count = statuses.count("low")
        healthy_count = statuses.count("healthy")
        inactive_count = critical_count
        active_count = total_products - inactive_count
        return {
            "items": items,
            "total": len(items),
            "summary": {
                "asOf": str(pd.to_datetime(inv["date"]).max().date()) if not inv.empty else None,
                "lowCoverageDays": LOW_COVERAGE_DAYS,
                "totalProducts": total_products,
                "activeProducts": active_count,
                "inactiveProducts": inactive_count,
                "totalUnits": total_units,
                "criticalProducts": critical_count,
                "lowProducts": low_count,
                "healthyProducts": healthy_count,
            },
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# POST /update — update stock with full payload
# ---------------------------------------------------------------------------
@router.post("/update")
def inventory_update(payload: dict, user: dict = Depends(require_permission(Permission.APPLY_INVENTORY))):
    try:
        product_id = payload.get("product_id")
        quantity = payload.get("quantity", 0)
        reason = payload.get("reason", "manual")
        from backend.services.inventory_service import adjust_inventory

        result = adjust_inventory(product_id, quantity, reason)
        return {"success": True, "adjustment": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# GET /optimize — list optimizations for all products (frontend uses ?limit=N)
# ---------------------------------------------------------------------------
@router.get("/optimize")
def inventory_optimize_list(limit: int = Query(20, ge=1, le=500), user: dict = Depends(_get_current_user)):

    try:
        prods = STORE.products()
        items = []
        for _, r in prods.head(limit).iterrows():
            pid = str(r["product_id"])
            plan = reorder_plan(STORE, pid)
            items.append({
                "product_id": pid,
                "product_name": str(r.get("product_name", pid)),
                "currentStock": plan.stock,
                "dailyDemand": round(plan.daily_demand, 1),
                "reorderPoint": plan.reorder_point,
                "reorderQty": plan.reorder_qty,
                "targetStock": plan.target_stock,
                "safetyStock": plan.safety_stock,
                "leadTime": plan.lead_time,
                "costSavings": plan.excess_holding_cost,
                "riskLevel": plan.risk,
            })
        return items
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# GET /optimize/{product_id} — single product optimization
# ---------------------------------------------------------------------------
@router.get("/optimize/{product_id}")
def inventory_optimize_get(product_id: str, user: dict = Depends(_get_current_user)):
    try:
        from backend.services.optimization_service import calculate_optimization

        result = calculate_optimization(product_id)
        return {"optimization": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/optimize")
def inventory_optimize(payload: dict, user: dict = Depends(_get_current_user)):
    try:
        product_id = payload.get("product_id")
        from backend.services.optimization_service import calculate_optimization

        result = calculate_optimization(product_id)
        return {"optimization": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/adjust")
def inventory_adjust(payload: dict, user: dict = Depends(require_permission(Permission.MANAGE_INVENTORY))):
    try:
        product_id = payload.get("product_id")
        quantity = payload.get("quantity", 0)
        reason = payload.get("reason", "manual")
        from backend.services.inventory_service import adjust_inventory

        result = adjust_inventory(product_id, quantity, reason)
        return {"success": True, "adjustment": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# POST /purchase-orders — create a new purchase order
# ---------------------------------------------------------------------------
@router.post("/purchase-orders")
def create_purchase_order(payload: dict, user: dict = Depends(require_permission(Permission.MANAGE_INVENTORY))):
    try:
        product_id = payload.get("product_id")
        quantity = payload.get("quantity", 0)
        notes = payload.get("notes")
        if not product_id:
            raise HTTPException(status_code=400, detail="Missing product_id")
        qty = int(quantity)
        if qty <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be a positive integer")
        prods = STORE.products()
        product_row = prods[prods["product_id"] == product_id]
        if product_row.empty:
            raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found")
        unit_cost = float(product_row.iloc[0].get("unit_cost", 0) or product_row.iloc[0].get("min_price", 0) or 0)
        total_cost = round(unit_cost * qty, 2)
        po_id = f"PO-{uuid.uuid4().hex[:8].upper()}"
        pos = STORE.purchase_orders()
        new_row = pd.DataFrame([{
            "po_id": po_id, "product_id": product_id, "quantity": qty,
            "unit_cost": unit_cost, "total_cost": total_cost,
            "notes": notes or "", "status": "created",
            "created_at": datetime.now(timezone.utc),
            "created_by": getattr(user, "email", "") or "",
        }])
        pos = pd.concat([pos, new_row], ignore_index=True)
        csv_path = DATA_DIR / "purchase_orders.csv"
        pos.to_csv(csv_path, index=False)
        STORE._cache["purchase_orders"] = pos
        LOGGER.info("Purchase order %s created for %s (qty=%s)", po_id, product_id, qty)
        return {"success": True, "po_id": po_id}
    except HTTPException:
        raise
    except Exception as exc:
        LOGGER.error("Failed to create purchase order: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# GET /purchase-orders — list all POs, optional ?status= filter
# ---------------------------------------------------------------------------
@router.get("/purchase-orders")
def list_purchase_orders(
    status: Optional[str] = Query(None),
    user: dict = Depends(require_permission(Permission.VIEW_INVENTORY)),
):
    try:
        pos = STORE.purchase_orders()
        if status:
            pos = pos[pos["status"] == status]
        items = pos.to_dict(orient="records")
        # Serialize created_at to ISO string
        for item in items:
            if hasattr(item.get("created_at"), "isoformat"):
                item["created_at"] = item["created_at"].isoformat()
        return {"items": items, "total": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# PATCH /purchase-orders/{po_id} — status transition: created→approved→received
# ---------------------------------------------------------------------------
_VALID_TRANSITIONS: dict[str, str] = {
    "created": "approved",
    "approved": "received",
}

@router.patch("/purchase-orders/{po_id}")
def update_purchase_order(
    po_id: str,
    payload: dict,
    user: dict = Depends(require_permission(Permission.MANAGE_INVENTORY)),
):
    try:
        action = payload.get("action")
        if action not in ["approve", "receive"]:
            raise HTTPException(status_code=400, detail=f"Invalid action '{action}'. Must be 'approve' or 'receive'.")

        pos = STORE.purchase_orders()
        mask = pos["po_id"] == po_id
        if not mask.any():
            raise HTTPException(status_code=404, detail=f"PO '{po_id}' not found")

        row_idx = pos[mask].index[0]
        current_status = str(pos.loc[row_idx, "status"])
        expected_from = "created" if action == "approve" else "approved"
        if current_status != expected_from:
            raise HTTPException(status_code=409, detail=f"PO is '{current_status}', cannot {action}")

        new_status = _VALID_TRANSITIONS[current_status]
        pos.loc[row_idx, "status"] = new_status
        pos.loc[row_idx, "updated_at"] = datetime.now(timezone.utc)
        pos.loc[row_idx, "updated_by"] = getattr(user, "email", "") or ""

        csv_path = DATA_DIR / "purchase_orders.csv"
        pos.to_csv(csv_path, index=False)
        STORE._cache["purchase_orders"] = pos

        # On receive: auto-adjust inventory stock
        if new_status == "received":
            product_id = str(pos.loc[row_idx, "product_id"])
            quantity = int(pos.loc[row_idx, "quantity"])
            from backend.services.inventory_service import adjust_inventory
            adjust_inventory(product_id, quantity, reason=f"PO {po_id} received")
            LOGGER.info("PO %s received — stock adjusted +%d for %s", po_id, quantity, product_id)

        LOGGER.info("PO %s status: %s → %s by %s", po_id, current_status, new_status, user.email if hasattr(user, 'email') else "unknown")
        return {"success": True, "po_id": po_id, "status": new_status}
    except HTTPException:
        raise
    except Exception as exc:
        LOGGER.error("Failed to update PO %s: %s", po_id, exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/summary")
def inventory_summary(user: dict = Depends(_get_current_user)):
    try:
        prods = STORE.products()
        inv = STORE.inventory()
        return {"total_products": len(prods), "total_inventory": sum(latest_stock(inv).values())}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/health")
def inventory_health(user: dict = Depends(_get_current_user)):
    try:
        statuses = [
            p.status for p in stock_positions(STORE.products(), STORE.inventory(), STORE.sales_daily())
        ]
        stockouts = statuses.count("out")
        low_stock = statuses.count("low")
        healthy = statuses.count("healthy")
        return {
            "stockouts": stockouts,
            "low_stock": low_stock,
            "healthy": healthy,
            "total": stockouts + low_stock + healthy,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/abc-analysis")
def inventory_abc_analysis(user: dict = Depends(_get_current_user)):
    try:
        from backend.services.analysis_service import abc_analysis

        result = abc_analysis()
        return {"abc_analysis": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/xyz-analysis")
def inventory_xyz_analysis(user: dict = Depends(_get_current_user)):
    try:
        from backend.services.analysis_service import xyz_analysis

        result = xyz_analysis()
        return {"xyz_analysis": result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/historical-download")
def inventory_historical_download(product_id: Optional[str] = Query(None), user: dict = Depends(_get_current_user)):
    try:
        inv = STORE.inventory()
        if product_id:
            inv = inv[inv["product_id"] == product_id]
        csv_path = INVENTORY_REPORTS_DIR / f"historical_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
        inv.to_csv(csv_path, index=False)
        return FileResponse(str(csv_path), media_type="text/csv", filename=csv_path.name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# --- Inventory RAG (lives under /api/v1/inventory space) ---

@router.post("/rag-query")
def inventory_rag_query(payload: dict, user: dict = Depends(require_permission(Permission.USE_COPILOT))):
    try:
        question = payload.get("question", "")
        from backend.knowledge.rag import rag_query
        return rag_query(
            question=question,
            product_id=payload.get("product_id"),
            source_type=payload.get("source_type", "inventory"),
            user_id=user.id,
            operational_context=payload.get("include_operational_context", True)
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
