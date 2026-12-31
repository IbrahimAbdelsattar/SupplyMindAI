from __future__ import annotations

from datetime import datetime, timezone, timedelta

import pandas as pd
from fastapi import APIRouter, Depends

from backend.analytics import (
    LOW_COVERAGE_DAYS,
    StockPosition,
    daily_demand,
    inventory_health_pct,
    latest_stock,
    load_model_metrics,
    model_status,
    reorder_plan,
    stock_positions,
)
from backend.dependencies import _get_current_user
from backend.globals import STORE

router = APIRouter(prefix="/api/v1/command-center", tags=["command-center"])

def _build_morning_brief(positions: list[StockPosition], mlops: dict) -> dict:
    now = datetime.now(timezone.utc)

    stockout_products = [p for p in positions if p.status == "out"]
    # Least stock left first, so the top priority is the most urgent product.
    low_stock_products = sorted(
        (p for p in positions if p.status == "low"), key=lambda p: p.coverage_days or 0
    )
    critical_count = len(stockout_products)
    warning_count = len(low_stock_products)
    healthy_count = len(positions) - critical_count - warning_count
    inventory_health = inventory_health_pct(positions)

    accuracy_pct = mlops.get("accuracy_pct")
    forecast_accuracy = None if accuracy_pct is None else round(accuracy_pct, 1)

    if critical_count > 0:
        supply_chain_status = "critical"
    elif warning_count > 2:
        supply_chain_status = "warning"
    else:
        supply_chain_status = "healthy"

    exec_parts = []
    if critical_count > 0:
        exec_parts.append(f"{critical_count} critical alert{'s' if critical_count != 1 else ''} require immediate attention")
    if warning_count > 0:
        exec_parts.append(f"{warning_count} product{'s' if warning_count != 1 else ''} running low on stock")
    if healthy_count > 0:
        exec_parts.append(f"{healthy_count} product{'s' if healthy_count != 1 else ''} operating normally")
    exec_parts.append(f"Inventory health is at {inventory_health}%")
    if forecast_accuracy is not None:
        exec_parts.append(f"Forecast accuracy at {forecast_accuracy}%")
    executive_summary = ". ".join(exec_parts) + "."
    if not executive_summary.strip():
        executive_summary = "All systems are operating within normal parameters."

    parts_ar = []
    if critical_count > 0:
        parts_ar.append(f"تنبيهات حرجة تحتاج إلى تدخل فوري: {critical_count}")
    if warning_count > 0:
        parts_ar.append(f"منتجات بمخزون منخفض: {warning_count}")
    if healthy_count > 0:
        parts_ar.append(f"منتجات بحالة طبيعية: {healthy_count}")
    parts_ar.append(f"صحة المخزون {inventory_health}%")
    if forecast_accuracy is not None:
        parts_ar.append(f"دقة التوقعات {forecast_accuracy}%")
    executive_summary_ar = "، ".join(parts_ar) + "."

    top_priority = ""
    top_priorityAr = ""
    if stockout_products:
        pname = stockout_products[0].product_name
        top_priority = f"Replenish {pname} immediately — currently out of stock"
        top_priorityAr = f"إعادة توريد {pname} فوريًا — نفد المخزون حالياً"
    elif low_stock_products:
        pname = low_stock_products[0].product_name
        top_priority = f"Reorder {pname} soon — stock critically low"
        top_priorityAr = f"إعادة طلب {pname} قريبًا — مخزون منخفض بشكل حرج"
    else:
        top_priority = "All systems operating within normal parameters"
        top_priorityAr = "جميع الأنظمة تعمل ضمن المعايير الطبيعية"

    return {
        "date": now.isoformat(),
        "executiveSummary": executive_summary,
        "executiveSummaryAr": executive_summary_ar,
        "criticalCount": critical_count,
        "warningCount": warning_count,
        "healthyCount": healthy_count,
        "topPriority": top_priority,
        "topPriorityAr": top_priorityAr,
        "forecastAccuracy": forecast_accuracy,
        "forecastStatus": model_status(mlops),
        "inventoryHealth": inventory_health,
        "supplyChainStatus": supply_chain_status,
    }


def _build_alerts(positions: list[StockPosition]) -> list[dict]:
    now = datetime.now(timezone.utc)
    alerts: list[dict] = []

    for position in positions:
        pid, pname, cat = position.product_id, position.product_name, position.category
        stock = position.stock

        if position.status == "out":
            alerts.append({
                "id": f"alert-stockout-{pid}",
                "title": f"Stockout: {pname}",
                "titleAr": f"نفاد مخزون: {pname}",
                "description": f"{pname} ({cat}) has zero stock. Immediate replenishment required.",
                "descriptionAr": f"{pname} ({cat}) لا يملك مخزونًا. إعادة توريد فورية مطلوبة.",
                "severity": "critical",
                "status": "active",
                "metric": "0 units",
                "currentValue": "0",
                "threshold": "> 0",
                "triggeredAt": now.isoformat(),
                "affectedProducts": [pid],
                "source": "Inventory Monitor",
                "sourceAr": "مراقب المخزون",
                "actionLabel": "Expedite Replenishment",
                "actionLabelAr": "تسريع التجديد",
            })
        elif position.status == "low":
            coverage = position.coverage_days
            alerts.append({
                "id": f"alert-low-{pid}",
                "title": f"Low Stock: {pname}",
                "titleAr": f"مخزون منخفض: {pname}",
                "description": f"Only {coverage:.1f} days of stock remaining. Reorder soon.",
                "descriptionAr": f"متبقي {coverage:.1f} أيام فقط من المخزون. أعد الطلب قريبًا.",
                "severity": "high" if coverage < 3 else "medium",
                "status": "active",
                "metric": f"{stock} units ({coverage:.1f}d coverage)",
                "currentValue": str(stock),
                "threshold": f"< {int(position.daily_demand * LOW_COVERAGE_DAYS)}",
                "triggeredAt": now.isoformat(),
                "affectedProducts": [pid],
                "source": "Inventory Monitor",
                "sourceAr": "مراقب المخزون",
                "actionLabel": "Reorder Now",
                "actionLabelAr": "إعادة الطلب الآن",
            })

    alerts.sort(key=lambda a: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(a["severity"], 4))
    return alerts


def _build_recommendations(positions: list[StockPosition], alerts: list[dict]) -> list[dict]:
    recs: list[dict] = []
    by_id = {p.product_id: p for p in positions}

    for alert in alerts:
        position = by_id.get((alert.get("affectedProducts") or [None])[0])
        if position is None:
            continue
        pid, pname = position.product_id, position.product_name
        plan = reorder_plan(STORE, pid)
        emergency = alert["severity"] == "critical"
        left = position.coverage_days
        # Stock that runs out before a delivery can arrive leaves days without sales.
        gap = max(0.0, plan.lead_time - left) if left is not None else 0.0

        recs.append({
            "id": f"rec-{pid}-{'replenish' if emergency else 'reorder'}",
            "title": f"{'Emergency Replenishment' if emergency else 'Reorder'}: {pname}",
            "titleAr": f"{'إعادة توريد طارئة' if emergency else 'إعادة طلب'}: {pname}",
            "description": (
                f"Order {plan.reorder_qty:,} units. Stock: {plan.stock:,}, "
                f"reorder point: {plan.reorder_point:,}, supplier lead time: {plan.lead_time} days."
            ),
            "descriptionAr": (
                f"اطلب {plan.reorder_qty:,} وحدة. المخزون: {plan.stock:,}، "
                f"نقطة إعادة الطلب: {plan.reorder_point:,}، مدة التوريد: {plan.lead_time} يوم."
            ),
            "priority": "urgent" if emergency else "high" if alert["severity"] == "high" else "medium",
            "category": "Inventory",
            "categoryAr": "المخزون",
            "impact": (
                f"Stock may run out about {gap:.0f} days before a new delivery arrives"
                if gap >= 1 else "Refills stock before it runs out"
            ),
            "impactAr": (
                f"قد ينفد المخزون قبل وصول التوريد بحوالي {gap:.0f} يوم"
                if gap >= 1 else "يعيد ملء المخزون قبل نفاده"
            ),
            "actionLabel": "Create Emergency PO" if emergency else "Create PO",
            "actionLabelAr": "إنشاء طلب شراء طارئ" if emergency else "إنشاء طلب شراء",
            "relatedAlertId": alert["id"],
        })

    return recs


def _build_health_metrics(
    positions: list[StockPosition], inv: pd.DataFrame, sales: pd.DataFrame, mlops: dict
) -> list[dict]:
    total_products = max(len(positions), 1)
    demand = {p.product_id: p.daily_demand for p in positions}

    def measure(stock: dict[str, int], sold_last_90_days: float) -> tuple[float, float, float]:
        day = [
            StockPosition(pid, pid, "", int(stock.get(pid, 0)), rate) for pid, rate in demand.items()
        ]
        out_rate = round(sum(p.status == "out" for p in day) / total_products * 100, 1)
        units = max(1, sum(max(0, p.stock) for p in day))
        return inventory_health_pct(day), out_rate, round(sold_last_90_days / 90 * 365 / units, 1)

    # The last 14 days of data, ending with the stock as it is now (including corrections
    # made after the recorded sales end).
    history: list[tuple[float, float, float]] = []
    sold = pd.Series(dtype=float)
    if not sales.empty and not inv.empty:
        end = pd.to_datetime(sales["date"]).max().normalize()
        sold = daily_demand(sales, 90 + 14).sum(axis=1).rolling(90).sum()
        levels = inv.pivot_table(index="date", columns="product_id", values="stock", aggfunc="last")
        levels = levels.sort_index().ffill()
        for day in pd.date_range(end - timedelta(days=13), end - timedelta(days=1)):
            known = levels.loc[:day]
            if not known.empty:
                row = known.iloc[-1].fillna(0)
                history.append(measure({str(k): int(v) for k, v in row.items()}, float(sold[day])))
    history.append(measure(latest_stock(inv), float(sold.iloc[-1]) if len(sold) else 0.0))

    inventory_health_hist = [h[0] for h in history]
    stockout_rate_hist = [h[1] for h in history]
    turnover_hist = [h[2] for h in history]
    inventory_health, stockout_rate, turnover = history[-1]

    from backend.routers.mlops import model_accuracy_history

    forecast_accuracy_hist = [point["accuracy"] for point in model_accuracy_history(mlops)]

    # Now calculate trend status and values dynamically based on history
    def get_trend_info(hist, is_lower_better=False):
        if len(hist) < 2:
            return "flat", "0.0%"
        first = hist[0]
        last = hist[-1]
        diff = last - first
        if abs(diff) < 0.05:
            return "flat", "0.0%"
        
        if diff > 0:
            trend = "down" if is_lower_better else "up"
            return trend, f"+{diff:.1f}%"
        else:
            trend = "up" if is_lower_better else "down"
            return trend, f"{diff:.1f}%"

    # Single months are noisy, so compare the two halves of the year.
    half = len(forecast_accuracy_hist) // 2
    forecast_trend, forecast_trend_val = get_trend_info(
        [sum(forecast_accuracy_hist[:half]) / half, sum(forecast_accuracy_hist[-half:]) / half]
        if half else []
    )
    inv_trend, inv_trend_val = get_trend_info(inventory_health_hist)
    stockout_trend, stockout_trend_val = get_trend_info(stockout_rate_hist, is_lower_better=True)
    
    # Turnover trend
    if len(turnover_hist) >= 2:
        diff_turn = turnover_hist[-1] - turnover_hist[0]
        if abs(diff_turn) < 0.05:
            turn_trend = "flat"
            turn_trend_val = "0.0x"
        elif diff_turn > 0:
            turn_trend = "up"
            turn_trend_val = f"+{diff_turn:.1f}x"
        else:
            turn_trend = "down"
            turn_trend_val = f"{diff_turn:.1f}x"
    else:
        turn_trend = "flat"
        turn_trend_val = "0.0x"

    metrics = []
    if mlops.get("accuracy_pct") is not None:
        metrics.append({
            "id": "hm-forecast",
            "label": "Forecast Accuracy",
            "labelAr": "دقة التوقعات",
            "value": round(mlops["accuracy_pct"], 1),
            "unit": "%",
            "unitAr": "%",
            # The score to beat: assuming next month repeats this month.
            "target": mlops["baseline"]["accuracy_pct"],
            "trend": forecast_trend,
            "trendValue": forecast_trend_val,
            "status": "healthy" if model_status(mlops) == "healthy" else "warning",
            "sparkData": forecast_accuracy_hist,
        })

    return metrics + [
        {
            "id": "hm-inventory",
            "label": "Inventory Health",
            "labelAr": "صحة المخزون",
            "value": inventory_health,
            "unit": "%",
            "unitAr": "%",
            "target": 90,
            "trend": inv_trend,
            "trendValue": inv_trend_val,
            "status": "healthy" if inventory_health >= 90 else "warning" if inventory_health >= 75 else "critical",
            "sparkData": inventory_health_hist,
        },
        {
            "id": "hm-stockout",
            "label": "Stock-out Rate",
            "labelAr": "معدل نفاد المخزون",
            "value": stockout_rate,
            "unit": "%",
            "unitAr": "%",
            "target": 2,
            "trend": stockout_trend,
            "trendValue": stockout_trend_val,
            "status": "healthy" if stockout_rate <= 2 else "warning" if stockout_rate <= 5 else "critical",
            "sparkData": stockout_rate_hist,
        },
        {
            "id": "hm-turnover",
            "label": "Inventory Turnover",
            "labelAr": "دوران المخزون",
            "value": turnover,
            "unit": "x/yr",
            "unitAr": " مرة/سنة",
            "target": 12,
            "trend": turn_trend,
            "trendValue": turn_trend_val,
            "status": "healthy" if turnover > 10 else "warning" if turnover > 5 else "critical",
            "sparkData": turnover_hist,
        },
    ]


def _build_insights(
    prods: pd.DataFrame, inv: pd.DataFrame, sales: pd.DataFrame, alerts: list[dict]
) -> list[dict]:
    now = datetime.now(timezone.utc)
    insights: list[dict] = []

    qty_col = "qty" if "qty" in sales.columns else "total_qty"

    if not sales.empty and "date" in sales.columns:
        # Compare the last two 30-day windows that have data.
        end = pd.to_datetime(sales["date"]).max().normalize()
        recent = sales[sales["date"] > end - timedelta(days=30)]
        older = sales[(sales["date"] > end - timedelta(days=60)) & (sales["date"] <= end - timedelta(days=30))]
        recent_total = int(recent[qty_col].sum()) if not recent.empty else 0
        older_total = int(older[qty_col].sum()) if not older.empty else 0
        if older_total > 0:
            change_pct = round((recent_total - older_total) / older_total * 100, 1)
            if abs(change_pct) > 10:
                direction = "increased" if change_pct > 0 else "decreased"
                insights.append({
                    "id": "ins-demand-trend",
                    "title": f"Demand {direction.title()} by {abs(change_pct)}%",
                    "titleAr": f"{'ارتفاع' if change_pct > 0 else 'انخفاض'} الطلب بنسبة {abs(change_pct)}%",
                    "body": f"30-day demand has {direction} {abs(change_pct)}% compared to the previous 30 days. {'Consider adjusting safety stock levels.' if change_pct > 0 else 'Review promotional activity or market conditions.'}",
                    "bodyAr": f"{'زاد' if change_pct > 0 else 'انخفاض'} الطلب خلال 30 يومًا بنسبة {abs(change_pct)}% مقارنة بالـ 30 يومًا السابقة.",
                    "category": "trend",
                    "timestamp": (now - timedelta(hours=2)).isoformat(),
                    "source": "Demand Intelligence",
                    "sourceAr": "ذكاء الطلب",
                    "actionable": True,
                })

    stockout_pids = [a["affectedProducts"][0] for a in alerts if a["severity"] == "critical" and a.get("affectedProducts")]
    if stockout_pids:
        insights.append({
            "id": "ins-stockout-risk",
            "title": f"{len(stockout_pids)} product{'s' if len(stockout_pids) != 1 else ''} at immediate stockout risk",
            "titleAr": f"{len(stockout_pids)} {'منتجات' if len(stockout_pids) != 1 else 'منتج'} في خطر نفاد فوري",
            "body": f"The following products need urgent replenishment: {', '.join(stockout_pids[:5])}. Delayed action may result in lost sales and reduced customer satisfaction.",
            "bodyAr": f"المنتجات التالية تحتاج إعادة توريد عاجلة: {', '.join(stockout_pids[:5])}.",
            "category": "risk",
            "timestamp": now.isoformat(),
            "source": "Inventory Monitor",
            "sourceAr": "مراقب المخزون",
            "actionable": True,
            "actionLabel": "View Affected Products",
            "actionLabelAr": "عرض المنتجات المتأثرة",
        })

    if not prods.empty:
        categories = prods["category"].unique() if "category" in prods.columns else []
        if len(categories) > 1:
            insights.append({
                "id": "ins-category-diversity",
                "title": f"Active across {len(categories)} categories",
                "titleAr": f"نشط عبر {len(categories)} فئات",
                "body": f"Inventory spans {len(categories)} categories ({', '.join(str(c) for c in categories[:4])}). Monitor category-level demand patterns for optimal allocation.",
                "bodyAr": f"المخزون يمتد عبر {len(categories)} فئات.",
                "category": "optimization",
                "timestamp": (now - timedelta(hours=6)).isoformat(),
                "source": "Portfolio Analyzer",
                "sourceAr": "محلل المحفظة",
                "actionable": True,
            })

    return insights


def _build_timeline(alerts: list[dict], mlops: dict, sales: pd.DataFrame) -> list[dict]:
    now = datetime.now(timezone.utc)
    events: list[dict] = []

    for i, alert in enumerate(alerts[:5]):
        events.append({
            "id": f"evt-alert-{i}",
            "title": alert["title"],
            "titleAr": alert["titleAr"],
            "description": alert["description"][:100],
            "descriptionAr": alert["descriptionAr"][:100],
            "timestamp": alert["triggeredAt"],
            "type": "alert",
            "severity": alert["severity"],
        })

    trained_at = mlops.get("trained_at") if mlops else None
    if trained_at:
        events.append({
            "id": "evt-mlops-retrain",
            "title": "Model retrained",
            "titleAr": "إعادة تدريب النموذج",
            "description": f"Model trained on {trained_at[:10]}",
            "descriptionAr": f"تم تدريب النموذج في {trained_at[:10]}",
            "timestamp": trained_at,
            "type": "forecast",
        })

    if not sales.empty:
        through = pd.to_datetime(sales["date"]).max().date()
        events.append({
            "id": "evt-data-through",
            "title": "Latest sales data",
            "titleAr": "أحدث بيانات المبيعات",
            "description": f"Sales are recorded through {through}",
            "descriptionAr": f"المبيعات مسجلة حتى {through}",
            "timestamp": datetime(through.year, through.month, through.day, tzinfo=timezone.utc).isoformat(),
            "type": "system",
        })

    events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
    return events[:8]


def _build_quick_actions(mlops: dict) -> list[dict]:
    trained_at = mlops.get("trained_at", "") if mlops else ""

    return [
        {
            "id": "qa-forecast",
            "label": "Run Demand Forecast",
            "labelAr": "تشغيل توقعات الطلب",
            "description": "Generate fresh demand forecast for all products",
            "descriptionAr": "توليد توقعات طلب جديدة لجميع المنتجات",
            "icon": "TrendingUp",
            "category": "forecast",
            "status": "idle",
        },
        {
            "id": "qa-snapshot",
            "label": "Inventory Snapshot",
            "labelAr": "لقطة مخزون",
            "description": "Refresh real-time inventory positions",
            "descriptionAr": "تحديث مواقع المخزون في الوقت الفعلي",
            "icon": "Package",
            "category": "inventory",
            "status": "idle",
        },
        {
            "id": "qa-reports",
            "label": "Generate Reports",
            "labelAr": "توليد التقارير",
            "description": "Create all standard CSV reports",
            "descriptionAr": "إنشاء جميع التقارير القياسية",
            "icon": "FileText",
            "category": "report",
            "status": "idle",
            "lastRun": trained_at or None,
        },
        {
            "id": "qa-retrain",
            "label": "Retrain Model",
            "labelAr": "إعادة تدريب النموذج",
            "description": "Retrain the demand forecasting model",
            "descriptionAr": "إعادة تدريب نموذج توقعات الطلب",
            "icon": "Brain",
            "category": "system",
            "status": "idle",
            "lastRun": trained_at or None,
        },
        {
            "id": "qa-sync",
            "label": "Sync Data",
            "labelAr": "مزامنة البيانات",
            "description": "Pull latest data from all sources",
            "descriptionAr": "سحب أحدث البيانات من جميع المصادر",
            "icon": "RefreshCw",
            "category": "system",
            "status": "idle",
        },
    ]


def _build_supply_chain_nodes(prods: pd.DataFrame, positions: list[StockPosition]) -> list[dict]:
    """Build supply chain network from real data sources."""
    suppliers = STORE.suppliers()
    raw_materials = STORE.raw_materials()
    bom = STORE.bom()
    contracts = STORE.contracts()

    # --- Supplier region aggregation ---
    region_stats = (
        suppliers.groupby("region")
        .agg(
            supplier_count=("supplier_id", "count"),
            avg_reliability=("reliability", "mean"),
            avg_lead_time=("lead_time_days", "mean"),
        )
        .reset_index()
    )

    def _supplier_status(avg_rel: float) -> str:
        if avg_rel >= 0.90:
            return "healthy"
        if avg_rel >= 0.80:
            return "warning"
        return "critical"

    # Region layout: Upper top, Delta mid, Giza bottom — suppliers on the left
    region_y = {"Upper": 20, "Delta": 50, "Giza": 80}
    supplier_nodes = []
    for _, row in region_stats.iterrows():
        region = row["region"]
        n = int(row["supplier_count"])
        rel = round(row["avg_reliability"] * 100, 1)
        lead = round(row["avg_lead_time"], 1)
        # Count materials sourced from this region
        region_suppliers = suppliers[suppliers["region"] == region]["supplier_id"].tolist()
        mat_count = len(raw_materials[raw_materials["supplier_id"].isin(region_suppliers)])
        supplier_nodes.append({
            "id": f"sc-sup-{region.lower()}",
            "label": f"{region} Suppliers",
            "labelAr": f"موردو {region}",
            "type": "supplier",
            "status": _supplier_status(row["avg_reliability"]),
            "x": 8,
            "y": region_y.get(region, 50),
            "connections": ["sc-raw"],
            "metric": f"{n} suppliers · {rel}% reliable · {lead}d lead · {mat_count} materials",
        })

    # --- Raw Materials Hub ---
    total_material_cost = raw_materials["unit_cost"].sum()
    unique_suppliers_for_materials = raw_materials["supplier_id"].nunique()
    materials_status = "healthy" if unique_suppliers_for_materials >= 3 else "warning"
    raw_material_node = {
        "id": "sc-raw",
        "label": "Raw Materials",
        "labelAr": "المواد الخام",
        "type": "warehouse",
        "status": materials_status,
        "x": 28,
        "y": 50,
        "connections": ["sc-mfg"],
        "metric": f"{len(raw_materials)} materials · ${total_material_cost:,.0f} total · {unique_suppliers_for_materials} suppliers",
    }

    # --- Manufacturing ---
    product_count = len(prods)
    bom_entries = len(bom)
    materials_per_product = round(bom_entries / product_count, 1) if product_count else 0
    categories = prods["category"].nunique() if "category" in prods.columns else 0
    mfg_status = "healthy" if product_count > 0 and materials_per_product > 0 else "warning"
    manufacturing_node = {
        "id": "sc-mfg",
        "label": "Manufacturing",
        "labelAr": "التصنيع",
        "type": "manufacturing",
        "status": mfg_status,
        "x": 48,
        "y": 50,
        "connections": ["sc-wh"],
        "metric": f"{product_count} products · {bom_entries} BOM entries · {categories} categories",
    }

    # --- Warehouse ---
    total_stock = sum(max(0, p.stock) for p in positions)
    stockout_count = sum(p.status == "out" for p in positions)
    low_stock_count = sum(p.status == "low" for p in positions)

    if stockout_count > 2:
        wh_status = "critical"
    elif stockout_count > 0 or low_stock_count > 3:
        wh_status = "warning"
    else:
        wh_status = "healthy"

    wh_metric_parts = [f"{total_stock:,} total stock"]
    if stockout_count > 0:
        wh_metric_parts.append(f"{stockout_count} stockouts")
    if low_stock_count > 0:
        wh_metric_parts.append(f"{low_stock_count} low stock")
    warehouse_node = {
        "id": "sc-wh",
        "label": "Warehouse",
        "labelAr": "المستودع",
        "type": "warehouse",
        "status": wh_status,
        "x": 68,
        "y": 35,
        "connections": ["sc-dist"],
        "metric": " · ".join(wh_metric_parts),
    }

    # --- Client Distribution ---
    client_count = contracts["client"].nunique() if len(contracts) > 0 else 0
    total_monthly_qty = int(contracts["monthly_qty"].sum()) if "monthly_qty" in contracts.columns else 0
    total_contract_value = int(contracts["price"].sum()) if "price" in contracts.columns else 0
    product_reach = contracts["product_id"].nunique() if "product_id" in contracts.columns else 0
    dist_status = "healthy" if client_count >= 10 else "warning" if client_count >= 5 else "critical"
    dist_node = {
        "id": "sc-dist",
        "label": "Distribution",
        "labelAr": "التوزيع",
        "type": "distribution",
        "status": dist_status,
        "x": 88,
        "y": 35,
        "connections": [],
        "metric": f"{client_count} clients · {total_monthly_qty:,} units/mo · {product_reach} products",
    }

    # --- Store Fulfillment (online + retail derived from contracts) ---
    high_volume_clients = len(contracts[contracts["monthly_qty"] > 200]) if "monthly_qty" in contracts.columns else 0
    store_status = "healthy" if stockout_count == 0 else "critical"
    store_node = {
        "id": "sc-store",
        "label": "Fulfillment",
        "labelAr": "التنفيذ",
        "type": "store",
        "status": store_status,
        "x": 88,
        "y": 70,
        "connections": [],
        "metric": f"{high_volume_clients} high-volume clients · {'All stocked' if stockout_count == 0 else f'{stockout_count} stockouts'}",
    }

    nodes = (
        supplier_nodes
        + [raw_material_node, manufacturing_node, warehouse_node, dist_node, store_node]
    )
    return nodes


@router.get("/dashboard")
def command_center_dashboard(user: dict = Depends(_get_current_user)):
    prods = STORE.products()
    inv = STORE.inventory()
    sales = STORE.sales_daily()
    mlops = load_model_metrics()
    positions = stock_positions(prods, inv, sales)
    alerts = _build_alerts(positions)

    return {
        "morningBrief": _build_morning_brief(positions, mlops),
        "alerts": alerts,
        "recommendations": _build_recommendations(positions, alerts),
        "healthMetrics": _build_health_metrics(positions, inv, sales, mlops),
        "insights": _build_insights(prods, inv, sales, alerts),
        "timeline": _build_timeline(alerts, mlops, sales),
        "quickActions": _build_quick_actions(mlops),
        "supplyChainNodes": _build_supply_chain_nodes(prods, positions),
        "copilotMessages": [],
    }
