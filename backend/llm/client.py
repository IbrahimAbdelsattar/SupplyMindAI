from __future__ import annotations

import os
import logging
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

LOGGER = logging.getLogger(__name__)

# Used when LLM_MODEL is not set. Free models come and go: check https://openrouter.ai/models
# when answers start coming from a fallback (GET /api/v1/insights/monitor/recent shows it).
DEFAULT_MODEL = "google/gemma-4-31b-it:free"
OMNIROUTE_DEFAULT_BASE_URL = "https://omniroute.wajehni-ai.space/v1"

# Tried in order when a call to the main model fails. Set LLM_FALLBACK_MODELS (comma
# separated, may be empty) to choose your own. These names only exist on OpenRouter-style
# gateways, so other providers get no fallback unless one is configured.
FALLBACK_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "z-ai/glm-5.3:free",
    "nvidia/nemotron-3.5-lightning:free",
]


def fallback_models(model: str, base_url: str | None) -> list[str]:
    configured = os.getenv("LLM_FALLBACK_MODELS")
    if configured is not None:
        names = [name.strip() for name in configured.split(",")]
    elif any(host in (base_url or "") for host in ("omniroute", "20128", "openrouter.ai")):
        names = FALLBACK_MODELS
    else:
        names = []
    return [name for name in names if name and name != model]


def _resolve_key() -> str | None:
    """Resolve LLM API key from env vars (priority order)."""
    for var in (
        "OMNIROUTE_API_KEY",
        "LLM_REASONING_API_KEY",
        "RAG_API_KEY",
        "CHATBOT_API_KEY",
        "OPENROUTER_API_KEY",
        "AGENTROUTER_API_KEY",
        "OPENAI_API_KEY",
    ):
        key = os.getenv(var)
        if key:
            key_str = key.strip()
            if key_str:
                LOGGER.info("Resolved LLM API key from environment variable '%s'", var)
                return key_str

    # If OmniRoute is the configured/default provider, allow fallback key so calls to proxy don't fail validation
    provider = os.getenv("LLM_PROVIDER", "omniroute").strip().lower()
    base_url = os.getenv("OMNIROUTE_BASE_URL") or os.getenv("LLM_BASE_URL") or OMNIROUTE_DEFAULT_BASE_URL
    if provider == "omniroute" or "omniroute" in base_url or "20128" in base_url or "localhost" in base_url or "127.0.0.1" in base_url:
        fallback_key = "omniroute-local-key"
        LOGGER.info("Using OmniRoute fallback gateway key for connection: %s", fallback_key)
        return fallback_key

    LOGGER.warning("No LLM API key could be resolved from any expected environment variable.")
    return None


def _resolve_provider(key: str | None) -> tuple[str, str, str]:
    """Detect provider, base_url, and default model."""
    provider = os.getenv("LLM_PROVIDER", "omniroute").strip().lower()

    # If key has a known prefix, override provider
    if key:
        if key.startswith("omni-") or key.startswith("sk-omni-"):
            provider = "omniroute"
        elif key.startswith("nvapi-"):
            provider = "nvidia"
        elif key.startswith("sk-or-"):
            provider = "openrouter"
        elif key.startswith("sk-") and provider not in ("omniroute", "openrouter"):
            provider = "openai"

    if provider == "omniroute":
        base_url = os.getenv("OMNIROUTE_BASE_URL") or os.getenv("LLM_BASE_URL") or OMNIROUTE_DEFAULT_BASE_URL
        return "omniroute", base_url, DEFAULT_MODEL
    elif provider == "openrouter":
        return "openrouter", "https://openrouter.ai/api/v1", DEFAULT_MODEL
    elif provider == "nvidia":
        return "nvidia", "https://integrate.api.nvidia.com/v1", DEFAULT_MODEL
    elif provider == "openai":
        return "openai", "https://api.openai.com/v1", DEFAULT_MODEL
    else:
        # Default to OmniRoute
        base_url = os.getenv("OMNIROUTE_BASE_URL") or os.getenv("LLM_BASE_URL") or OMNIROUTE_DEFAULT_BASE_URL
        return "omniroute", base_url, DEFAULT_MODEL


def _omniroute_headers() -> dict[str, str]:
    return {
        "HTTP-Referer": "https://supplymind.ai",
        "X-Title": "SupplyMind AI",
    }


def get_active_provider() -> str:
    """Returns the resolved active LLM provider (e.g. 'omniroute', 'openrouter', 'nvidia', 'openai')."""
    key = _resolve_key()
    provider, _, _ = _resolve_provider(key)
    return provider


def build_chat_model(
    *,
    model: str,
    api_key: str,
    base_url: str | None,
    temperature: float,
    max_tokens: int,
    timeout: float,
    max_retries: int | None = None,
) -> Runnable:
    """A chat model that moves on to the next fallback model when a call fails.

    Streaming falls back too, as long as the failure comes before the first token.
    """
    headers = {}
    if any(host in (base_url or "") for host in ("omniroute", "20128", "openrouter.ai")):
        headers = _omniroute_headers()
    if base_url:
        # Some gateways ignore the key LangChain sends when base_url is overridden.
        headers["Authorization"] = f"Bearer {api_key}"

    others = fallback_models(model, base_url)
    if max_retries is None:
        # With other models to turn to, repeating a failing call only keeps the user waiting.
        max_retries = 1 if others else 3

    def create(name: str) -> ChatOpenAI:
        return ChatOpenAI(
            model=name,
            api_key=api_key,
            base_url=base_url or None,
            temperature=temperature,
            max_tokens=max_tokens,
            default_headers=headers or None,
            max_retries=max_retries,
            timeout=timeout,
        )

    main = create(model)
    return main.with_fallbacks([create(name) for name in others]) if others else main


def configured_retries(*names: str) -> int | None:
    """The first of these environment variables that is set, as a number of retries."""
    return next((int(os.environ[name]) for name in names if os.getenv(name)), None)


from functools import lru_cache

@lru_cache(maxsize=8)
def get_llm(temperature: float = 0.1, max_tokens: int = 1024) -> Runnable | None:
    """
    Unified client factory. Returns a chat model or None.
    Auto-detects provider, model, base_url and configuration, applying fallbacks.
    """
    from dotenv import load_dotenv
    from pathlib import Path
    # Resolve the project root (two levels up from this file) to correctly load the top-level .env
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env", override=True)

    # Configure LangSmith tracing for all LLM calls
    try:
        from backend.knowledge.langsmith_tracing import configure_langsmith
        configure_langsmith()
    except Exception:
        pass
    
    # Audit log print diagnostics as required by Phase 2
    LOGGER.info("LLM_MODEL=%s", os.getenv("LLM_MODEL"))
    LOGGER.info("OMNIROUTE_API_KEY exists=%s", bool(os.getenv("OMNIROUTE_API_KEY")))
    LOGGER.info("OPENROUTER_API_KEY exists=%s", bool(os.getenv("OPENROUTER_API_KEY")))
    LOGGER.info("AGENTROUTER_API_KEY exists=%s", bool(os.getenv("AGENTROUTER_API_KEY")))

    key = _resolve_key()
    if not key:
        LOGGER.warning("No LLM API key configured — returning None and disabling AI features")
        return None

    provider, detected_url, detected_model = _resolve_provider(key)
    base_url = os.getenv("LLM_BASE_URL") or detected_url
    model = os.getenv("LLM_MODEL") or detected_model
    if model and model.startswith("LLM_MODEL="):
        model = model.replace("LLM_MODEL=", "").strip()

    try:
        return build_chat_model(
            model=model,
            api_key=key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=float(os.getenv("LLM_TIMEOUT", "30.0")),
            max_retries=configured_retries("LLM_MAX_RETRIES"),
        )
    except Exception as exc:
        LOGGER.error("Could not create the LLM client for %s: %s", model, exc)
        return None


@lru_cache(maxsize=1)
def get_llm_info() -> dict:
    """Returns resolved LLM configuration for diagnostics."""
    from dotenv import load_dotenv
    from pathlib import Path
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env", override=True)

    key = _resolve_key()
    if not key:
        return {
            "model": None,
            "base_url": None,
            "api_key_configured": False,
        }
    
    provider, detected_url, detected_model = _resolve_provider(key)
    base_url = os.getenv("LLM_BASE_URL") or detected_url
    model = os.getenv("LLM_MODEL") or detected_model
    if model and model.startswith("LLM_MODEL="):
        model = model.replace("LLM_MODEL=", "").strip()
    
    return {
        "model": model,
        "base_url": base_url,
        "api_key_configured": True,
    }


def is_copilot_enabled() -> bool:
    if os.getenv("ENABLE_COPILOT", "true").lower() not in {"true", "1", "yes", "on"}:
        return False
    return get_llm() is not None


def is_rag_enabled() -> bool:
    if os.getenv("ENABLE_RAG", "true").lower() not in {"true", "1", "yes", "on"}:
        return False
    return get_llm() is not None


def is_ai_insights_enabled() -> bool:
    if os.getenv("ENABLE_AI_INSIGHTS", "true").lower() not in {"true", "1", "yes", "on"}:
        return False
    return get_llm() is not None


def is_forecast_insights_enabled() -> bool:
    if os.getenv("ENABLE_FORECAST_INSIGHTS", "true").lower() not in {"true", "1", "yes", "on"}:
        return False
    return get_llm() is not None
