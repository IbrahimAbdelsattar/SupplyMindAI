import asyncio
import logging
import os
import time
from typing import Any, AsyncGenerator, Dict

from backend.ai.orchestrator.agent_factory import AgentFactory
from backend.ai.orchestrator.config import config
from backend.ai.orchestrator.intent_detector import IntentDetector
from backend.ai.orchestrator.response_validator import ResponseValidator, StreamGate
from backend.ai.orchestrator.telemetry import telemetry_logger
from backend.guardrails.input_guardrails import InputGuardrails
from backend.llm.errors import ERROR_MESSAGES, error_code

LOGGER = logging.getLogger(__name__)

# Topics the intent detector knows by another name than the agent that handles them.
_AGENT_FOR_INTENT = {"reports": "report", "settings": "customer_support"}


class AIOrchestrator:
    """The central enterprise AI Orchestration Gateway for SupplyMind AI."""

    def __init__(self) -> None:
        self.input_guardrails = InputGuardrails()
        self.intent_detector = IntentDetector()
        self.response_validator = ResponseValidator()

    def _route(self, query: str, product_id: str | None, mode: str) -> tuple[str, float, str | None]:
        """Pick the agent: (agent type, confidence, product in scope).

        mode="business"  → Inventory / Stock Mind (data + RAG)
        mode="support"   → Customer service only, never any business data
        mode="technical" → by intent, unless RESTRICT_CHATBOT (default) keeps it to support
        """
        if mode == "business":
            return "inventory", 1.0, product_id
        restricted = os.getenv("RESTRICT_CHATBOT", "true").lower() in {"true", "1", "yes", "on"}
        if mode == "support" or restricted:
            return "customer_support", 1.0, None

        detected = self.intent_detector.detect_intent(query)
        intent, confidence = detected.get("intent", "unknown"), detected.get("confidence", 0.0)
        agent = _AGENT_FOR_INTENT.get(intent, intent)
        if confidence < config.INTENT_CONFIDENCE_THRESHOLD or agent in ("unknown", "customer_support"):
            return "customer_support", confidence, None
        return agent, confidence, product_id

    def _validated(self, result: Dict[str, Any], agent: str, user_id: str, session_id: str) -> Dict[str, Any]:
        answer = self.response_validator.validate_response(
            text=result.get("answer", ""), user_id=user_id, session_id=session_id
        )
        return {**result, "answer": answer, "engine": f"orchestrator:{agent}"}

    @staticmethod
    def _log(agent: str, confidence: float, started: float, error: Exception | None = None) -> None:
        telemetry_logger.log_routing(
            agent_selected=agent,
            routing_confidence=confidence,
            latency_ms=(time.monotonic() - started) * 1000,
            success=error is None,
            **({"error": str(error)} if error else {}),
        )

    def execute_query(
        self,
        query: str,
        user_id: str,
        session_id: str,
        product_id: str | None = None,
        mode: str = "business",
    ) -> Dict[str, Any]:
        """Process user request synchronously through the complete orchestration lifecycle."""
        def failure(code: str) -> Dict[str, Any]:
            return {
                "answer": ERROR_MESSAGES[code], "sources": [], "grounded": False,
                "engine": "orchestrator", "error": code,
            }

        started = time.monotonic()
        if not self.input_guardrails.check(query, user_id=user_id, session_id=session_id).passed:
            LOGGER.warning("Query blocked by input guardrails: %s", query[:200])
            return failure("blocked")

        agent, confidence, product_id = self._route(query, product_id, mode)
        try:
            result = AgentFactory.get_agent(agent).execute(query, user_id, session_id, product_id)
        except Exception as exc:
            LOGGER.exception("Orchestration execution failed: %s", exc)
            self._log(agent, confidence, started, exc)
            return failure(error_code(exc))
        self._log(agent, confidence, started)
        return self._validated(result, agent, user_id, session_id)

    async def stream_query(
        self,
        query: str,
        user_id: str,
        session_id: str,
        product_id: str | None = None,
        mode: str = "business",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Process user request asynchronously yielding tokens and statuses."""
        def failure(code: str) -> Dict[str, Any]:
            return {"type": "error", "code": code, "message": ERROR_MESSAGES[code]}

        started = time.monotonic()
        guard = await asyncio.to_thread(self.input_guardrails.check, query, user_id=user_id, session_id=session_id)
        if not guard.passed:
            LOGGER.warning("Query blocked by input guardrails: %s", query[:200])
            yield failure("blocked")
            return

        agent, confidence = "unknown", 0.0
        try:
            agent, confidence, product_id = await asyncio.to_thread(self._route, query, product_id, mode)
            instance = await asyncio.to_thread(AgentFactory.get_agent, agent)
            gate = StreamGate()
            async for event in instance.astream_execute(query, user_id, session_id, product_id):
                if event["type"] == "token":
                    event = {**event, "text": gate.push(event["text"])}
                    if not event["text"]:
                        continue
                if event["type"] == "result":
                    event = self._validated(event, agent, user_id, session_id)
                    self._log(agent, confidence, started)
                yield event
        except Exception as exc:
            LOGGER.exception("Orchestration streaming failed: %s", exc)
            self._log(agent, confidence, started, exc)
            yield failure(error_code(exc))
