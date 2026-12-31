# SupplyMind AI — API Reference

Base URLs  
- Backend (dev): `http://localhost:8081`  
- Frontend proxies `/api` and `/auth` to backend via Vite

Root: `GET /` → `{"message":"Hello from the main app!"}`  
Health: `GET /api/v1/health` → `{"status":"healthy","llm_available":true|false,"llm_service":"openai"}`

---

## Auth — `/auth`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/login` | None | Login with `{email, password}` |
| POST | `/auth/refresh` | None | Refresh access token with `{refresh_token}` |
| POST | `/auth/logout` | `get_current_user` | Logout (placeholder, returns `{message}`) |
| PATCH | `/auth/change-password` | `get_current_user` | Change password with `{current_password, new_password}` |

**POST /auth/login** request:
```json
{ "email": "<work email>", "password": "<your password>" }
```
**POST /auth/login** response:
```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": "uuid",
    "email": "admin@supplymind.local",
    "name": "Admin",
    "role": "admin"
  }
}
```

**POST /auth/refresh** request:
```json
{ "refresh_token": "..." }
```
Response: same as login (new `access_token` + new `refresh_token`).

---

## Auth Admin — `/auth/admin`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/auth/admin/users` | `require_permission(MANAGE_USERS)` | List all users |
| GET | `/auth/admin/users/me` | `get_current_user` | Get current user profile |
| POST | `/auth/admin/users` | `require_permission(MANAGE_USERS)` | Create user with `{name, email, password, role}` |
| PATCH | `/auth/admin/users/{id}` | `require_permission(MANAGE_USERS)` | Update user (body: `UserUpdateRequest`) |
| DELETE | `/auth/admin/users/{id}` | `require_permission(MANAGE_USERS)` | Soft-delete user |

**UserUpdateRequest:**
```json
{ "name": "str?", "role": "str?", "is_active": "bool?" }
```
**UserOut:**
```json
{
  "id": "str",
  "name": "str",
  "email": "str",
  "role": "str",
  "is_active": true,
  "created_at": "datetime",
  "updated_at": "datetime?"
}
```

---

## Forecast — `/api/v1/forecast`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/forecast/predict` | `require_permission(GENERATE_FORECASTS)` | Generate forecast for a product |
| GET | `/api/v1/forecast/kpi` | `require_permission(VIEW_ANALYTICS)` | Get forecast KPI metrics |
| GET | `/api/v1/forecast/hierarchy` | `require_permission(VIEW_ANALYTICS)` | Get product hierarchy |
| GET | `/api/v1/forecast/hierarchy/top-selling` | `require_permission(VIEW_ANALYTICS)` | Get top-selling products |
| POST | `/api/v1/forecast/insights` | `require_permission(GENERATE_INSIGHTS)` | Same as `/insights/generate`, wrapped in `insights` |
| POST | `/api/v1/forecast/insights/stream` | `require_permission(GENERATE_INSIGHTS)` | Same as `/insights/generate/stream` |
| POST | `/api/v1/forecast/reasoning/stream` | `require_permission(GENERATE_FORECASTS)` | SSE explanation of a product's forecast |
| GET | `/api/v1/forecast/intelligence/analyze?product_id=` | `require_permission(VIEW_FORECASTS)` | Yearly trend, seasonality, measured accuracy |
| GET | `/api/v1/forecast/intelligence/scenarios?product_id=&months=3` | `require_permission(VIEW_FORECASTS)` | Low, expected and high demand |
| GET | `/api/v1/forecast/intelligence/anomalies?product_id=` | `require_permission(VIEW_FORECASTS)` | Weeks with unusual sales |

**POST /forecast/reasoning/stream** request (the server looks the figures up itself):
```json
{ "product_id": "str", "horizon_days": 90, "question": "str?", "language": "en | ar" }
```

**POST /forecast/predict** request:
```json
{ "product_id": "str", "horizon_days": 90 }
```

**ForecastPredictResponse:**
```json
{
  "product_id": "str",
  "horizon_days": 90,
  "series": [
    { "date": "2025-01-01", "actual": null, "forecast": 100.0, "lower": null, "upper": null }
  ],
  "monthly_summary": [
    { "period": "2025-01", "predicted_demand": 3100.0, "confidence_level": 85.0, "demand_trend": "increasing", "revenue_forecast": 15500.0 }
  ]
}
```

**KPIResponse:**
```json
{
  "forecast_accuracy": 87.5,
  "total_stockout_days": 12,
  "inventory_turnover": 4.2,
  "service_level": 96.0
}
```

---

## Inventory — `/api/v1/inventory`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/inventory/products` | `get_current_user` | List products with optional `?category=` filter |
| GET | `/api/v1/inventory` | `get_current_user` | Alias for products list |
| GET | `/api/v1/inventory/stats` | `get_current_user` | Aggregate inventory stats |
| GET | `/api/v1/inventory/reports` | `get_current_user` | List generated report files |
| GET | `/api/v1/inventory/reports/{filename}` | `get_current_user` | Download report file |
| GET | `/api/v1/inventory/risk` | `get_current_user` | Stockout risk assessment |
| GET | `/api/v1/inventory/summary` | `get_current_user` | Inventory summary counts |
| GET | `/api/v1/inventory/turnover` | `get_current_user` | Turnover metrics |
| GET | `/api/v1/inventory/abc` | `get_current_user` | ABC analysis |
| GET | `/api/v1/inventory/xyz` | `get_current_user` | XYZ analysis |
| GET | `/api/v1/inventory/reorder` | `get_current_user` | Reorder recommendations |
| GET | `/api/v1/inventory/stockout-risk` | `get_current_user` | Stockout risk per product |
| GET | `/api/v1/inventory/raw-materials` | `VIEW_INVENTORY` | Raw-material catalog, recorded stock balances, and saved supplier quotes |
| PUT | `/api/v1/inventory/raw-materials/{material_id}` | `MANAGE_INVENTORY` | Replace the physical stock count with `{"on_hand": 0}` or another nonnegative whole count |
| PUT | `/api/v1/inventory/raw-materials/{material_id}/quote` | `MANAGE_INVENTORY` | Save `supplier_name`, `unit_price` in EGP, and nonnegative `lead_time_days` for a material |
| GET | `/api/v1/inventory/material-plan` | `GENERATE_FORECASTS` | Forecast-based BOM requirements for `product_id` and a `horizon_days` of 30, 90, or 180 |
| GET | `/api/v1/inventory/production-plan` | `GENERATE_FORECASTS` | Minimum raw-material purchases and earliest estimated build schedule for `product_id`, `target_units`, and optional `daily_capacity` and `deadline_days` |

Material plans apply the on-hand stock once over the selected forecast horizon. Each line reports units per product, required quantity, purchase quantity, remaining stock, and the first month with a shortage. An unrecorded balance returns `null` for `on_hand`, `to_buy`, and `remaining`.

A production target plans minimum purchases from the positive gap between BOM requirements and recorded on-hand stock. The schedule uses the entered daily capacity and saved supplier lead times, assuming all recommended orders are placed at the start. Prices come from saved supplier quotes in EGP. Missing stock or quotes leave affected estimates unknown. An omitted daily capacity still allows material planning and leaves completion unknown.

**InventorySummaryOut:**
```json
{
  "asOf": "2025-03-20",
  "totalProducts": 500,
  "activeProducts": 480,
  "inactiveProducts": 20,
  "totalUnits": 25000,
  "criticalProducts": 5,
  "lowProducts": 25,
  "healthyProducts": 450
}
```

**InventoryRecommendation:**
```json
{
  "sku": "SKU001",
  "name": "Product Name",
  "current_stock": 50,
  "min_stock": 100,
  "max_stock": 500,
  "reorder_point": 120,
  "recommended_order": 70,
  "order_urgency": "high",
  "expected_lead_time_days": 14,
  "notes": ""
}
```

**InventoryItemOut:**
```json
{
  "sku": "str", "name": "str", "category": "str",
  "productType": "", "active": true,
  "stock": 0, "averageDailyDemand": 0.0,
  "coverageDays": null, "coverageLabel": "",
  "stockStatus": "Healthy", "lastUpdated": "",
  "sourceText": ""
}
```

---

## Insights — `/api/v1/insights`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/insights/generate` | `require_permission(GENERATE_INSIGHTS)` | Generate AI insights for a product |
| POST | `/api/v1/insights/generate/stream` | `require_permission(GENERATE_INSIGHTS)` | SSE-streamed AI insight generation |
| GET | `/api/v1/insights/monitor/stats` | `require_permission(VIEW_MLOPS)` | LLM monitor statistics |
| GET | `/api/v1/insights/monitor/recent` | `require_permission(VIEW_MLOPS)` | Recent LLM calls |
| GET | `/api/v1/insights/monitor/cache` | `require_permission(VIEW_MLOPS)` | Response cache statistics |

**POST /insights/generate** request:
```json
{ "product_id": "str", "language": "en | ar" }
```

Answers 404 for an unknown product, 503 when no AI model is configured and 502 when the model fails.
Each insight has `title`, `description`, `evidence`, `impact`, `direction` and `factor`.

SSE events, the same for every streaming endpoint:
- `event: status` → `{"code": "reading | writing | tools", "message": "..."}`
- `event: token` → `{"text": "..."}`
- `event: result` → the final object
- `event: error` → `{"code": "blocked | unavailable | failed", "message": "..."}`
- `event: done` → `{"elapsed_ms": 1234}`, always last

---

## Settings — `/api/v1/settings`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/settings` | `get_current_user` | Get user settings |
| PUT | `/api/v1/settings` | `get_current_user` | Save user settings |

**UserSettingsPayload:**
```json
{
  "theme": "dark?",
  "notifications": {},
  "language": "en?",
  "display": {},
  "name": "str?"
}
```

PUT response returns the updated settings dict.

---

## Knowledge — `/api/v1`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/knowledge/ingest` | `get_current_user` | Ingest document chunk |
| POST | `/knowledge/search` | `get_current_user` | Semantic search across knowledge base |
| POST | `/rag/query` | `get_current_user` | RAG query with context retrieval |
| POST | `/copilot/chat` | `get_current_user` | Copilot chat with iteration limits |
| GET | `/knowledge/status` | `get_current_user` | Knowledge base health status |

`/rag/query` request: `{ "question": "str", "selected_sku": "str?" }`  
`/copilot/chat` request: `{ "message": "str", "context": "str?", "selected_sku": "str?" }`

---

## Command Center — `/api/v1/command-center`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/command-center/morning-brief` | `get_current_user` | Full morning brief |
| GET | `/api/v1/command-center/morning-brief/{category}` | `get_current_user` | Brief by category |
| GET | `/api/v1/command-center/daily-snapshot` | `get_current_user` | Daily snapshot |
| GET | `/api/v1/command-center/overview` | `get_current_user` | Dashboard overview |
| GET | `/api/v1/command-center/health` | `get_current_user` | System health status |
| GET | `/api/v1/command-center/alerts-feed` | `get_current_user` | Active alerts feed |
| GET | `/api/v1/command-center/top-products` | `get_current_user` | Top products list |
| GET | `/api/v1/command-center/insights-feed` | `get_current_user` | Recent insights |
| GET | `/api/v1/command-center/recommendations` | `get_current_user` | Recommendations |
| GET | `/api/v1/command-center/kpi-cards` | `get_current_user` | KPI cards data |
| GET | `/api/v1/command-center/activity-log` | `get_current_user` | Recent activity log |

---

## MLOps — `/api/v1/mlops`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/mlops/metrics` | `get_current_user` | Model performance metrics |
| GET | `/api/v1/mlops/model-card` | `get_current_user` | Model card details |
| GET | `/api/v1/mlops/accuracy` | `get_current_user` | Accuracy over time |
| GET | `/api/v1/mlops/features` | `get_current_user` | Feature list |
| GET | `/api/v1/mlops/data-drift` | `get_current_user` | Data drift analysis |
| GET | `/api/v1/mlops/retrain-log` | `get_current_user` | Retrain history log |
| POST | `/api/v1/mlops/retrain` | `require_permission(GENERATE_FORECASTS)` | Trigger model retrain |
| GET | `/api/v1/mlops/history` | `get_current_user` | Model version history |
| GET | `/api/v1/mlops/online-metrics` | `get_current_user` | Online inference metrics |
| GET | `/api/v1/mlops/feature-importance` | `get_current_user` | Feature importance scores |

---

## System — `/api/v1/system`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/system/alerts` | `get_current_user` | List alerts (`?type=&severity=&acknowledged=`) |
| POST | `/api/v1/system/alerts/acknowledge` | `get_current_user` | Acknowledge alerts `{ids: ["..."]}` |
| POST | `/api/v1/system/alerts/dismiss` | `get_current_user` | Dismiss alerts `{ids: ["..."]}` |
| GET | `/api/v1/system/alerts/{id}` | `get_current_user` | Get single alert |
| GET | `/api/v1/system/reports` | `get_current_user` | List all report types |
| POST | `/api/v1/system/reports/generate` | `get_current_user` | Generate new report |
| GET | `/api/v1/system/reports/{type}` | `get_current_user` | List reports by type |
| GET | `/api/v1/system/reports/{type}/download` | `get_current_user` | Download latest report |
| GET | `/api/v1/system/reports/{type}/download/{filename}` | `get_current_user` | Download by filename |
| GET | `/api/v1/system/reports/{type}/historical` | `get_current_user` | Historical reports |
| DELETE | `/api/v1/system/reports/{type}` | `get_current_user` | Delete report by type |

**AlertItem:**
```json
{
  "id": "str", "type": "str", "severity": "str",
  "title": "str", "description": "str", "product_id": "str",
  "created_at": "datetime",
  "acknowledged": false, "acknowledged_at": null, "acknowledged_by": null
}
```

**ReportItem:**
```json
{
  "id": "str", "title": "str", "description": "str?",
  "type": "str", "format": "str",
  "period_start": "str", "period_end": "str",
  "generated_at": "datetime", "date": "str?",
  "status": "ready", "file_size": null, "download_url": null
}
```

---

## Notifications — `/api/v1/notifications`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/notifications` | `get_current_user` | List notifications (`?unread_only=`) |
| PUT | `/api/v1/notifications/{notification_id}/read` | `get_current_user` | Mark notification as read |

**NotificationItem:**
```json
{
  "id": "str",
  "type": "stockout|low_stock|system|forecast",
  "severity": "critical|high|medium|info",
  "title": "str", "description": "str",
  "product_id": "str?", "created_at": "datetime",
  "read": false, "read_at": null
}
```

---

## Quick Actions — `/api/v1`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/forecast/run` | `require_permission(MANAGE_MLOPS)` | Run forecast action |
| POST | `/api/v1/inventory/snapshot` | `require_permission(MANAGE_INVENTORY)` | Reload stock and update what the assistants know |
| POST | `/api/v1/reports/generate` | `require_permission(GENERATE_REPORTS)` | Generate AI reports |

---

## Data — `/api/v1/data`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/data/products` | `get_current_user` | Get products data |

---

## Storage — `/api/v1/storage`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/storage/health` | `get_current_user` | Check storage service health |

Returns:
```json
{
  "status": "healthy|unavailable",
  "storage_available": true|false,
  "message": "..."
}
```

---

## Auth Flow Summary

1. **Login** — `POST /auth/login` with `{email, password}` → receives `access_token` (1hr), `refresh_token` (30d), user object
2. **Store** — Frontend writes to `localStorage` keys: `sm_access_token`, `sm_refresh_token`, `sm_user`
3. **Authenticate** — All non-auth endpoints require `Authorization: Bearer <access_token>` header
4. **Auto-refresh** — `api.ts` fetch wrapper decodes JWT, checks `exp` before call; if expired, calls `POST /auth/refresh` with stored `refresh_token`, retries original request once
5. **Session expiry** — If refresh also fails, redirects to `/login`
6. **Logout** — `POST /auth/logout` + clear `localStorage`

## RBAC Permissions

Defined in `backend/auth/rbac.py`. Permission gating uses `require_permission(Permission.<name>)`:

| Permission | Endpoints |
|---|---|
| `MANAGE_USERS` | `POST/PATCH/DELETE /auth/admin/users` |
| `GENERATE_FORECASTS` | `POST /forecast/predict`, `POST /forecast/reasoning/stream` |
| `VIEW_FORECASTS` | `GET /forecast/intelligence/*` |
| `MANAGE_INVENTORY` | `POST /inventory/snapshot` |
| `MANAGE_MLOPS` | `POST /forecast/run`, `POST /mlops/train` |
| `VIEW_ANALYTICS` | `GET /forecast/kpi`, `GET /forecast/hierarchy`, `GET /forecast/hierarchy/top-selling` |
| `GENERATE_INSIGHTS` | `POST /insights/generate`, `POST /forecast/insights` and their streams |
| `GENERATE_REPORTS` | `POST /reports/generate` |
