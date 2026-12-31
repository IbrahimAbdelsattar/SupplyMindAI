"""What users are told when an AI feature fails. The cause goes to the log only."""

from __future__ import annotations


class ModelUnavailable(RuntimeError):
    """No LLM is configured."""


ERROR_MESSAGES = {
    "blocked": "Security check triggered. Your request was flagged as unsafe or contains potential policy violations.",
    "unavailable": "AI answers are not set up yet. Ask an administrator to configure an AI model.",
    "failed": "The AI could not answer this time. Please try again.",
}


def error_code(exc: Exception) -> str:
    return "unavailable" if isinstance(exc, ModelUnavailable) else "failed"
