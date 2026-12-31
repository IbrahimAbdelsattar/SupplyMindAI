from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException
from backend.auth.rbac import Permission
from backend.dependencies import require_permission
from backend.globals import STORE, load_ml_model
from backend.knowledge import hooks
from backend.knowledge.config import get_knowledge_settings
from backend.knowledge.indexing import index_inventory
from backend.routers.system import _generate_all_reports

LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["quick-actions"])

def _retrain() -> None:
    from backend.services.model_training import TrainingInProgress, retrain_and_activate

    try:
        retrain_and_activate()
    except TrainingInProgress as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        LOGGER.error("Model training failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Model training failed") from exc


@router.post("/forecast/run")
def run_forecast(user: dict = Depends(require_permission(Permission.MANAGE_MLOPS))):
    """Retrain the demand model and regenerate the forecast for every product."""
    _retrain()
    return {"status": "success", "message": "Forecasting model pipeline run successfully."}


@router.post("/inventory/snapshot")
def inventory_snapshot(user: dict = Depends(require_permission(Permission.MANAGE_INVENTORY))):
    """Reload stock from the data files and update what the assistants know about it."""
    try:
        STORE._cache.clear()
        products = len(STORE.products())
        counts = index_inventory() if get_knowledge_settings().indexing_enabled else None
    except Exception as exc:
        LOGGER.error("Inventory snapshot failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Could not refresh the inventory snapshot.") from exc

    message = f"Stock reloaded for {products} products."
    if counts and counts["failed"]:
        message += f" The assistant's knowledge could not be updated for {counts['failed']} of them."
    elif counts:
        message += f" The assistant's knowledge is up to date ({counts['indexed']} changed)."
    return {"status": "success", "message": message, "products": products, "knowledge": counts}

@router.post("/reports/generate")
def generate_reports(user: dict = Depends(require_permission(Permission.GENERATE_REPORTS))):
    """Generate all standard CSV reports."""
    try:
        LOGGER.info("Generating standard CSV reports via Quick Action...")
        reports = _generate_all_reports(user.id)
        if not reports:
            raise HTTPException(status_code=500, detail="No reports generated — check data availability")
        LOGGER.info(f"Generated {len(reports)} reports successfully.")
        return {"status": "success", "message": f"Generated {len(reports)} reports", "reports": [r.model_dump() for r in reports]}
    except Exception as exc:
        LOGGER.error(f"Report generation failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))

@router.post("/mlops/train")
def train_model_endpoint(user: dict = Depends(require_permission(Permission.MANAGE_MLOPS))):
    """Retrain the demand forecasting model."""
    _retrain()
    return {"status": "success", "message": "Model retrained successfully."}


@router.post("/data/sync")
def sync_data(user: dict = Depends(require_permission(Permission.MANAGE_DATA))):
    """Sync and reload data from CSV files and refresh all data caches."""
    try:
        LOGGER.info("Syncing data and clearing caches...")
        STORE._cache.clear()
        
        # Verify model loading
        load_ml_model()
        hooks.on_data_reloaded()
        LOGGER.info("Data sync completed successfully.")
        return {"status": "success", "message": "Data synchronized successfully."}
    except Exception as exc:
        LOGGER.error(f"Data sync failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
