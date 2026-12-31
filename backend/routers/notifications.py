from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from backend.dependencies import _get_current_user
from backend.globals import PROJECT_ROOT, STORE
from backend.knowledge.auth import AuthUser
from backend.schemas.notifications import NotificationItem

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

# Containers persist only STORAGE_PATH; anything elsewhere is lost on redeploy.
NOTIFICATIONS_DIR = Path(os.getenv("STORAGE_PATH") or PROJECT_ROOT) / "notifications"
os.makedirs(NOTIFICATIONS_DIR, exist_ok=True)

_notifications_file = NOTIFICATIONS_DIR / "notifications.json"

# Notifications describe shared stock levels, so the items themselves are global.
# Whether one has been read or deleted belongs to each user and is stored apart.
_USER_STATE_DIR = NOTIFICATIONS_DIR / "user_state"

# Guards every read-modify-write below (route handlers run in a thread pool).
_lock = threading.RLock()


def _read_json(path: Path, default):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, data) -> None:
    """Replace the file atomically so a crash cannot leave it half written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    os.replace(tmp, path)


def _load_notifications() -> list[dict]:
    return _read_json(_notifications_file, [])


def _save_notifications(items: list[dict]) -> None:
    _write_json(_notifications_file, items)


def _user_state_path(user_id: str) -> Path:
    return _USER_STATE_DIR / f"{hashlib.sha256(user_id.encode()).hexdigest()}.json"


def _load_user_state(user_id: str) -> dict:
    return _read_json(_user_state_path(user_id), {"read": {}, "deleted": []})


def _notifications_for(user_id: str) -> list[dict]:
    state = _load_user_state(user_id)
    deleted = set(state["deleted"])
    items = []
    for item in _load_notifications():
        if item["id"] in deleted:
            continue
        read_at = state["read"].get(item["id"])
        items.append({**item, "read": True, "read_at": read_at} if read_at else item)
    return items


def _require_notification(user_id: str, notification_id: str) -> None:
    if not any(n["id"] == notification_id for n in _notifications_for(user_id)):
        raise HTTPException(status_code=404, detail="Notification not found")


def _generate_notifications() -> list[NotificationItem]:
    """Scan current alerts and create notifications for new conditions."""
    with _lock:
        return _generate_notifications_locked()


def _generate_notifications_locked() -> list[NotificationItem]:
    existing = _load_notifications()
    existing_keys = {n.get("type", "") + ":" + n.get("product_id", "") for n in existing}

    prods = STORE.products()
    inv = STORE.inventory()
    sales = STORE.sales_daily()
    now = datetime.now(timezone.utc)

    new_notifications: list[NotificationItem] = []
    for _, r in prods.iterrows():
        pid = str(r["product_id"])
        pname = str(r.get("product_name", pid))
        cat = str(r.get("category", ""))

        latest = inv[inv["product_id"] == pid]
        stock = 0
        if not latest.empty:
            try:
                stock = int(latest.sort_values("date").iloc[-1]["stock"])
            except (ValueError, TypeError):
                stock = 0

        sales_sub = sales[sales["product_id"] == pid]
        qty_col = "qty" if "qty" in sales_sub.columns else "total_qty"
        demand = float(sales_sub[qty_col].tail(30).mean()) if not sales_sub.empty else 0.0
        demand = demand if not pd.isna(demand) else 0.0

        if stock <= 0:
            key = f"stockout:{pid}"
            if key not in existing_keys:
                new_notifications.append(NotificationItem(
                    id=str(uuid.uuid4()),
                    type="stockout",
                    severity="critical",
                    title=f"Stockout: {pname}",
                    description=f"{pname} ({cat}) has zero stock. Immediate replenishment required.",
                    product_id=pid,
                    created_at=now,
                ))
        elif demand > 0 and stock / demand < 5:
            coverage = stock / demand
            key = f"low_stock:{pid}"
            if key not in existing_keys:
                new_notifications.append(NotificationItem(
                    id=str(uuid.uuid4()),
                    type="low_stock",
                    severity="high",
                    title=f"Low Stock: {pname}",
                    description=f"Only {coverage:.1f} days of stock remaining for {pname}. Reorder soon.",
                    product_id=pid,
                    created_at=now,
                ))

    if new_notifications:
        all_items = existing + [n.model_dump() for n in new_notifications]
        _save_notifications(all_items)

    return new_notifications


@router.get("")
def list_notifications(user: AuthUser = Depends(_get_current_user)):
    _generate_notifications()
    with _lock:
        items = _notifications_for(user.id)
    # created_at is an ISO string once reloaded from disk
    items.sort(key=lambda n: str(n.get("created_at", "")), reverse=True)
    return {"notifications": items, "total": len(items)}


@router.get("/unread-count")
def unread_count(user: AuthUser = Depends(_get_current_user)):
    _generate_notifications()
    with _lock:
        items = _notifications_for(user.id)
    return {"count": sum(1 for n in items if not n.get("read", False))}


@router.post("/{notification_id}/read")
def mark_read(notification_id: str, user: AuthUser = Depends(_get_current_user)):
    with _lock:
        _require_notification(user.id, notification_id)
        state = _load_user_state(user.id)
        state["read"][notification_id] = datetime.now(timezone.utc).isoformat()
        _write_json(_user_state_path(user.id), state)
    return {"ok": True}


@router.post("/read-all")
def mark_all_read(user: AuthUser = Depends(_get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    with _lock:
        state = _load_user_state(user.id)
        for n in _notifications_for(user.id):
            if not n.get("read", False):
                state["read"][n["id"]] = now
        _write_json(_user_state_path(user.id), state)
    return {"ok": True}


@router.delete("/{notification_id}")
def delete_notification(notification_id: str, user: AuthUser = Depends(_get_current_user)):
    with _lock:
        _require_notification(user.id, notification_id)
        state = _load_user_state(user.id)
        state["deleted"].append(notification_id)
        state["read"].pop(notification_id, None)
        _write_json(_user_state_path(user.id), state)
    return {"ok": True}
