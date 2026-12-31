from __future__ import annotations

import json
import os
import sys
# Ensure we can import from backend.x
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import uuid
from datetime import date, datetime, timedelta, timezone
import time
import logging
from pathlib import Path
from typing import Any, Literal, Optional
from urllib.parse import urlparse

import pandas as pd
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Response, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import select
from dotenv import load_dotenv

from backend.db import SessionLocal, create_tables


# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

load_dotenv(PROJECT_ROOT / ".env", override=True)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        # Default dev origins: frontend (5173 Vite, 3000 alt, 8080 nginx/Docker) and backend (8000, 8081)
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080,http://127.0.0.1:8080,http://localhost:8000,http://127.0.0.1:8000,http://localhost:8081,http://127.0.0.1:8081",
    ).split(",")
    if origin.strip()
]
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()

# In development, allow all hosts so the browser can reach /docs on any port.
# In production, restrict to the configured list.
# NOTE: Starlette's TrustedHostMiddleware only bypasses validation when the
# list is exactly ["*"]. Mixing "*" with other hosts causes exact-match
# against the literal string "*", rejecting real host headers (400 Bad Request).
_raw_allowed_hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver,*")
if ENVIRONMENT != "production":
    ALLOWED_HOSTS = ["*"]
else:
    _parsed = [h.strip() for h in _raw_allowed_hosts.split(",") if h.strip()]
    # If wildcard is present anywhere, simplify to ["*"] so Starlette
    # correctly bypasses host validation for all incoming requests.
    if "*" in _parsed:
        ALLOWED_HOSTS = ["*"]
    else:
        # Always include production domains alongside user-configured hosts
        _defaults = {"supplymind.tech", "api.supplymind.tech", "*.supplymind.tech"}
        # Trust the hostnames of configured CORS origins. The frontend calls the
        # API from its own origin, so a new deployment domain must not silently
        # 400 every request with "Invalid host header" just because ALLOWED_HOSTS
        # was not updated alongside ALLOWED_ORIGINS.
        for _origin in ALLOWED_ORIGINS:
            try:
                _host = urlparse(_origin).hostname
            except ValueError:
                continue
            if _host:
                _defaults.add(_host)
        ALLOWED_HOSTS = list(set(_parsed) | _defaults)


if ENVIRONMENT == "production" and not ALLOWED_ORIGINS:
    raise RuntimeError("ALLOWED_ORIGINS must be configured in production")

# ---------------------------------------------------------------------------
# Logging — DEBUG in dev, INFO in production
# ---------------------------------------------------------------------------
_LOG_LEVEL = logging.DEBUG if ENVIRONMENT != "production" else logging.INFO
logging.basicConfig(
    level=_LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
# Silence noisy third-party loggers even in debug mode
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logger = logging.getLogger("backend")



from backend.globals import STORE, ML_MODEL, FORECAST_INTELLIGENCE



from contextlib import asynccontextmanager

def _start_monthly_retraining_loop():
    import threading
    import time
    from ml_platform.models.demand_forecasting_pipeline import METRICS_OUT

    def _loop():
        # Wait a bit after startup for DB migrations and uvicorn startup to complete
        time.sleep(15)
        while True:
            try:
                last_trained = None
                if os.path.exists(METRICS_OUT):
                    with open(METRICS_OUT, "r") as f:
                        try:
                            metrics = json.load(f)
                            trained_at_str = metrics.get("trained_at")
                            if trained_at_str:
                                last_trained = datetime.fromisoformat(trained_at_str)
                        except Exception as json_err:
                            logger.warning("[ML] Failed to parse model metrics JSON: %s", json_err)
                
                # If never trained, or trained more than 30 days ago
                now = datetime.now(timezone.utc) if (last_trained and last_trained.tzinfo) else datetime.now()
                if last_trained is None or (now - last_trained).days >= 30:
                    logger.info("[ML] Scheduled monthly retraining triggered automatically...")
                    from backend.services.model_training import retrain_and_activate
                    retrain_and_activate(wait=True)
                    logger.info("[ML] Scheduled monthly retraining completed successfully.")
            except Exception as e:
                logger.error("[ML] Scheduled monthly retraining failed: %s", e)
            
            # Sleep for 1 day
            time.sleep(86400)

    threading.Thread(target=_loop, daemon=True).start()

# Define lifespan first so it can be passed to FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI):
    global ML_MODEL, FORECAST_INTELLIGENCE
    import backend.globals as bg
    from backend.bootstrap import init_ml_model, load_environment
    load_environment()

    # Required Environment Variables Validation
    # The API itself never talks to Redis (only the Celery worker does), and
    # DATABASE_URL is not needed when SQLite is chosen explicitly. Requiring them
    # would push such deployments into ENVIRONMENT=development, which switches off
    # rate limiting, output guardrails and HSTS.
    use_sqlite = os.getenv("DB_USE_SQLITE", "").lower() in {"1", "true", "yes", "on"}
    if not os.getenv("REDIS_URL"):
        logger.warning("REDIS_URL not set — background worker tasks are unavailable")
    required_vars = [] if use_sqlite else ["DATABASE_URL"]
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.error("❌ CRITICAL: Missing required environment variables: %s", missing_vars)
        if ENVIRONMENT == "production":
            raise RuntimeError(f"Missing required environment variables: {missing_vars}")

    db_ok = False
    try:
        _run_migrations()
        create_tables()
        
        try:
            from sqlalchemy import text
            from backend.db import engine
            with engine.begin() as conn:
                conn.execute(text("""
                    ALTER TABLE users 
                    ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255),
                    ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN DEFAULT TRUE NOT NULL,
                    ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP WITH TIME ZONE,
                    ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER DEFAULT 0 NOT NULL,
                    ADD COLUMN IF NOT EXISTS locked_until TIMESTAMP WITH TIME ZONE;
                """))
            logger.info("[DB] ✅ Patched users table with new authentication columns")
        except Exception as patch_exc:
            logger.warning("[DB] ⚠️ Could not patch users table: %s", patch_exc)

        from backend.db import seed_database
        seed_database()
        db_ok = True
        logger.info("[DB] ✅ Database connected and schema up to date")
    except Exception as exc:
        logger.error("[DB] ❌ Database connection or migration failed: %s. Continuing without DB.", exc)

    # ── ML Model ─────────────────────────────────────────────────────────────
    ml_ok = False
    ml_trained = False
    try:
        ML_MODEL = init_ml_model(STORE)
        bg.ML_MODEL = ML_MODEL
        ml_ok = True
        ml_trained = bool(getattr(ML_MODEL, "is_trained_model_loaded", False))
        if ml_trained:
            logger.info("[ML]  ✅ Demand forecast model loaded (trained pickle)")
        else:
            logger.info("[ML]  ℹ️  Demand forecast model ready (CSV-based, no trained pickle found)")
        # Start monthly background retraining loop
        _start_monthly_retraining_loop()
    except Exception as exc:
        logger.error("[ML]  ❌ ML model initialization failed: %s", exc)

    # ── RAG Service ──────────────────────────────────────────────────────────
    rag_ok = False
    try:
        from backend.knowledge.client import is_knowledge_available
        if is_knowledge_available():
            rag_ok = True
            logger.info("[RAG] ✅ Native knowledge service registered")
        else:
            logger.warning("[RAG] ⚠️  Native knowledge service unavailable")
    except Exception as exc:
        logger.error("[RAG] ❌ Native knowledge service initialization failed: %s", exc)

    # ── Forecast Intelligence ─────────────────────────────────────────────────
    fi_ok = False
    try:
        from backend.services.forecast_intelligence_service import ForecastIntelligenceService
        csv_path = Path(os.getenv("FORECAST_CSV_PATH", str(PROJECT_ROOT / "ml_platform" / "models" / "future_forecast.csv")))
        FORECAST_INTELLIGENCE = ForecastIntelligenceService(csv_path)
        bg.FORECAST_INTELLIGENCE = FORECAST_INTELLIGENCE
        fi_ok = True
        logger.info("[FI]  ✅ Forecast Intelligence service loaded (csv=%s)", csv_path.name)
    except Exception as exc:
        logger.error("[FI]  ❌ Forecast Intelligence initialization failed: %s", exc)

    # ── LLM / AI Config ──────────────────────────────────────────────────────
    try:
        from backend.llm.client import get_llm_info, is_copilot_enabled, is_rag_enabled, is_forecast_insights_enabled
        llm_info = get_llm_info()
        llm_ok = llm_info.get("api_key_configured", False)
        llm_model = llm_info.get("model", "unknown")
        llm_base_url = llm_info.get("base_url", "")
        if llm_ok:
            logger.info("[LLM] ✅ LLM configured — model=%s  base_url=%s", llm_model, llm_base_url)
        else:
            logger.warning("[LLM] ⚠️  LLM API key not configured — AI chat/insights will be disabled")
        logger.info(
            "[LLM] Feature flags — copilot=%s  rag=%s  forecast_insights=%s",
            is_copilot_enabled(), is_rag_enabled(), is_forecast_insights_enabled(),
        )
    except Exception as exc:
        logger.warning("[LLM] ⚠️  Could not read LLM config: %s", exc)

    # ── Data Files ───────────────────────────────────────────────────────────
    required_csvs = ["products.csv", "sales_daily.csv", "inventory.csv"]
    optional_csvs = ["suppliers.csv", "contracts.csv", "bom.csv", "raw_materials.csv", "production_schedule.csv"]
    for csv_name in required_csvs:
        p = DATA_DIR / csv_name
        if p.exists():
            logger.info("[DATA] ✅ %s (%s KB)", csv_name, p.stat().st_size // 1024)
        else:
            logger.error("[DATA] ❌ MISSING required file: %s", csv_name)
    for csv_name in optional_csvs:
        p = DATA_DIR / csv_name
        if not p.exists():
            logger.debug("[DATA] ℹ️  Optional file not found: %s", csv_name)

    # ── Startup Summary ──────────────────────────────────────────────────────
    port = int(os.getenv("PORT", "8001"))
    logger.info("=" * 60)
    logger.info("  SupplyMindAI Backend — READY")
    logger.info("  Environment : %s", ENVIRONMENT.upper())
    logger.info("  DB          : %s", "✅ connected" if db_ok else "❌ FAILED")
    logger.info("  ML Model    : %s", "✅ trained pkl" if ml_trained else ("✅ CSV mode" if ml_ok else "❌ FAILED"))
    logger.info("  RAG Service : %s", "✅ ready" if rag_ok else "⚠️  unavailable")
    logger.info("  Forecast AI : %s", "✅ loaded" if fi_ok else "⚠️  unavailable")
    logger.info("  Docs        : http://localhost:%s/docs", port)
    logger.info("  Health      : http://localhost:%s/api/v1/health", port)
    logger.info("=" * 60)

    if rag_ok:
        # Last, because it reads the forecasts loaded above, and in the background, because
        # the first start may have to download the embedding model.
        from backend.knowledge import hooks
        hooks.on_startup()

    yield
    
    logger.info("Shutting down SupplyMindAI Backend...")

# -----------------------------------------------------------------------------
# App
# -----------------------------------------------------------------------------
app = FastAPI(
    title="SupplyMindAI API",
    version="1.0.0",
    description="AI-powered supply chain demand forecasting and inventory optimization platform.",
    lifespan=lifespan,
    docs_url="/docs" if ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if ENVIRONMENT != "production" else None,
    openapi_url="/openapi.json" if ENVIRONMENT != "production" else None,
)

# -----------------------------------------------------------------------------
# Guardrails Middleware + shared monitor
# -----------------------------------------------------------------------------
from backend.guardrails import GuardrailsConfig, GuardrailMonitor
from backend.guardrails.middleware import GuardrailsMiddleware

guardrail_monitor = GuardrailMonitor(GuardrailsConfig())
app.add_middleware(GuardrailsMiddleware, monitor=guardrail_monitor)
app.state.guardrail_monitor = guardrail_monitor

# ── Auth Middleware ─────────────────────────────────────────────────────────────
from backend.auth.middleware import AuthMiddleware
app.add_middleware(AuthMiddleware)
# -----------------------------------------------------------------------------

# Mount local storage router
try:
    from backend.routers.storage import router as storage_router
    app.include_router(storage_router)
    logger.info("Storage router mounted")
except Exception as exc:
    logger.warning("Storage router not loaded: %s", exc)

# Mount knowledge / RAG / copilot router
try:
    from backend.routers.knowledge import router as knowledge_router
    app.include_router(knowledge_router, prefix="/api/v1")
    logger.info("Knowledge router mounted at /api/v1")
except Exception as exc:
    logger.warning("Knowledge router not loaded: %s", exc)

_ROUTERS_TO_LOAD = [
    ("backend.routers.login", "router"),
    ("backend.routers.auth", "router"),
    ("backend.routers.system", "router"),
    ("backend.routers.mlops", "router"),
    ("backend.routers.insights", "router"),
    ("backend.routers.settings", "router"),
    ("backend.routers.inventory_domain", "router"),
    ("backend.routers.data", "router"),
    ("backend.routers.forecasting", "router"),
    ("backend.routers.notifications", "router"),
    ("backend.routers.command_center", "router"),
    ("backend.routers.quick_actions", "router"),
]


import importlib
for module_name, router_attr in _ROUTERS_TO_LOAD:
    try:
        mod = importlib.import_module(module_name)
        router_obj = getattr(mod, router_attr)
        app.include_router(router_obj)
        logger.info("Mounted router %s", module_name)
    except Exception as exc:
        logger.warning("Failed to load router %s: %s", module_name, exc)

from fastapi.responses import JSONResponse

@app.get("/", include_in_schema=False)
def read_root():
    """
    Root endpoint returning basic structured information.
    """
    return {
        "name": "SupplyMindAI API",
        "version": "1.0.0",
        "status": "online",
        "environment": ENVIRONMENT,
        "docs": "/docs",
        "health": "/api/v1/health"
    }

@app.get("/api/v1", include_in_schema=False)
def read_api_root():
    return {"status": "ok", "message": "SupplyMindAI API is running"}


from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Pydantic echoes the submitted value in "input" (and "ctx"), which for the
    # auth routes means passwords. Keep those out of both logs and responses.
    errors = [{key: err[key] for key in ("type", "loc", "msg") if key in err} for err in exc.errors()]
    logger.warning(
        "🚫 SUCCESS_FAIL_AUDIT | VALIDATION FAILURE | Request: %s %s | Errors: %s",
        request.method,
        request.url.path,
        json.dumps(errors)
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": errors}
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(
        "⚠️ SUCCESS_FAIL_AUDIT | HTTP FAILURE | Request: %s %s | Status: %s | Detail: %s",
        request.method,
        request.url.path,
        exc.status_code,
        exc.detail
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback as _tb
    tb_str = _tb.format_exc()
    logger.critical(
        "SUCCESS_FAIL_AUDIT | GLOBAL EXCEPTION | Request: %s %s | Error: %s | Type: %s | Traceback:\n%s",
        request.method,
        request.url.path,
        str(exc),
        type(exc).__name__,
        tb_str,
    )
    content = {"detail": "An unexpected server error occurred."}
    if ENVIRONMENT != "production":
        content["error_type"] = type(exc).__name__
        content["error_msg"] = str(exc)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=content
    )

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    # X-XSS-Protection is obsolete and can introduce vulnerabilities. CSP is the modern standard.
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if ENVIRONMENT == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # Content-Security-Policy is intentionally omitted here as it is applied by Nginx
        # on the frontend. Applying it here blocks the frontend from loading external resources.
    return response


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    try:
        response = await call_next(request)
        duration = time.time() - start_time
        status_code = response.status_code
        
        if status_code >= 500:
            logger.error(
                "❌ SUCCESS_FAIL_AUDIT | FAILURE (5xx) | Request: %s %s | Status: %s | Duration: %.4fs",
                request.method,
                request.url.path,
                status_code,
                duration
            )
        elif status_code >= 400:
            logger.warning(
                "⚠️ SUCCESS_FAIL_AUDIT | FAILURE (4xx) | Request: %s %s | Status: %s | Duration: %.4fs",
                request.method,
                request.url.path,
                status_code,
                duration
            )
        else:
            logger.info(
                "✅ SUCCESS_FAIL_AUDIT | SUCCESS | Request: %s %s | Status: %s | Duration: %.4fs",
                request.method,
                request.url.path,
                status_code,
                duration
            )
        return response
    except Exception as exc:
        duration = time.time() - start_time
        logger.error(
            "SUCCESS_FAIL_AUDIT | UNHANDLED FAILURE | Request: %s %s | Error: %s | Duration: %.4fs",
            request.method,
            request.url.path,
            str(exc),
            duration,
            exc_info=True
        )
        raise exc


# Starlette runs the most recently added middleware first. These two go last so
# that host checks happen before any work, and CORS headers are present even on
# 400/429 responses produced by the middleware above.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health() -> dict[str, Any]:
    # Database check
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(select(1))
        db_ok = True
    except Exception:
        pass
    finally:
        db.close()

    from backend.llm.client import get_llm_info, is_copilot_enabled, is_rag_enabled, is_forecast_insights_enabled
    
    llm_info = get_llm_info()
    llm_available = llm_info.get("api_key_configured", False)
    
    provider = None
    model = None
    if llm_available:
        model = llm_info.get("model")
        base_url = llm_info.get("base_url", "")
        if base_url:
            if "api.openai.com" in base_url:
                provider = "openai"
            elif "integrate.api.nvidia.com" in base_url:
                provider = "nvidia"
            elif "openrouter.ai" in base_url:
                provider = "openrouter"
            elif "omniroute" in base_url or "20128" in base_url:
                provider = "omniroute"
            else:
                provider = os.getenv("LLM_PROVIDER", "omniroute")
        else:
            provider = os.getenv("LLM_PROVIDER", "omniroute")

    data_ok = all((DATA_DIR / name).exists() for name in ["products.csv", "sales_daily.csv", "inventory.csv"])
    try:
        from backend.knowledge.client import is_knowledge_available
        from backend.knowledge.config import get_knowledge_settings

        k_settings = get_knowledge_settings()
        knowledge_ok = is_knowledge_available()
    except Exception:
        k_settings = None
        knowledge_ok = False

    # Retraining replaces the model in backend.globals, so read it from there.
    import backend.globals as bg
    ml_service = bg.ML_MODEL

    return {
        "status": "ok",
        "backend": "healthy",
        "database": db_ok,
        "llm": llm_available,
        "provider": provider,
        "model": model,
        "rag": is_rag_enabled(),
        "forecast_insights": is_forecast_insights_enabled(),
        "copilot": is_copilot_enabled(),
        "time": datetime.now(timezone.utc).isoformat(),
        "components": {
            "data_csv": data_ok,
            "ml_model": ml_service is not None,
            "ml_trained": bool(getattr(ml_service, "is_trained_model_loaded", False)),
            "omniroute_key": llm_available,
            "openrouter_key": llm_available,
            "knowledge_configured": bool(k_settings and k_settings.is_configured),
            "knowledge_connected": knowledge_ok,
            "langsmith_tracing": os.getenv("LANGCHAIN_TRACING_V2", "").lower() in {"1", "true", "yes", "on"},
        },
    }


def _run_migrations() -> None:
    alembic_ini = Path(__file__).resolve().parent / "alembic.ini"
    if not alembic_ini.exists():
        logger.info("No alembic.ini found — skipping Alembic migrations, using create_tables()")
        return
    try:
        from alembic.config import Config
        from alembic import command

        cfg = Config(str(alembic_ini))
        command.upgrade(cfg, "head")
        logger.info("Alembic migrations up to date")
    except Exception as exc:
        logger.warning("Alembic migration failed (%s), falling back to create_tables()", exc)


# -----------------------------------------------------------------------------
# Entry point
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.getenv("PORT", "8001"))
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=port,
        reload=ENVIRONMENT == "development",
        log_level="info",
    )
    # Force reload: 3
