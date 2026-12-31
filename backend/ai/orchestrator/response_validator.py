import logging
import re

from backend.guardrails.output_guardrails import OutputGuardrails

LOGGER = logging.getLogger(__name__)

class StreamGate:
    """Lets text through while it is written, but nothing that looks like a secret.

    The start of a possible secret is held back until it proves harmless. After a real one
    nothing more is sent; the final, redacted answer then replaces what is on screen.
    """

    _MAY_BECOME_SECRET = re.compile(
        r"(?:(?:password|secret|token|api[_-]?key)\s*(?:[=:]\s*\S*)?|BEGIN\s[\w ]*|\b\d{4}\s(?:\d{4}\s){0,2}\d{0,4})$",
        re.IGNORECASE,
    )

    def __init__(self) -> None:
        self._text, self._sent, self._closed = "", 0, False

    def push(self, text: str) -> str:
        """Add what the model wrote; returns the part that may be shown now."""
        self._text += text
        self._closed = self._closed or any(p.search(self._text) for p, _ in OutputGuardrails.FORBIDDEN_OUTPUT_PATTERNS)
        if self._closed:
            return ""
        held = self._MAY_BECOME_SECRET.search(self._text)
        end = max(self._sent, held.start() if held else len(self._text))
        shown, self._sent = self._text[self._sent:end], end
        return shown


class ResponseValidator:
    """Validates generated agent response text against security and hallucination guardrails."""

    def __init__(self) -> None:
        self.guardrails = OutputGuardrails()

    def validate_response(self, text: str, user_id: str | None = None, session_id: str | None = None) -> str:
        """Inspect response text. Redact private information or log warnings for high uncertainty."""
        try:
            # Check for secrets/PII leak
            result = self.guardrails.check_output(
                output=text,
                user_id=user_id
            )
            
            # If blocked due to sensitive data, sanitize and redact
            if not result.passed:
                LOGGER.warning("Response check failed safety guardrails. Redacting content.")
                return self.guardrails.sanitize_output(text)

            # Check for hallucinations or uncertainty warnings and log them
            violations = result.violations
            if violations:
                LOGGER.info("Response validation violations: %s", [v.details for v in violations])

        except Exception as exc:
            LOGGER.error("Response validation failed: %s", exc)

        return text
