"""LLM calls whose answer is one JSON object, in one piece or streamed."""

from __future__ import annotations

import json
from typing import Any, AsyncGenerator, Callable

from langchain_core.messages import BaseMessage

from backend.llm.client import get_active_provider
from backend.llm.errors import ModelUnavailable
from backend.llm.monitor import monitor_llm_call

Parser = Callable[[dict[str, Any]], dict[str, Any]]

LANGUAGE_NAMES = {"en": "English", "ar": "Arabic (natural, simple Egyptian business Arabic)"}


def language_rule(language: str) -> str:
    return (
        f"Write every text value in {LANGUAGE_NAMES.get(language, LANGUAGE_NAMES['en'])}. "
        "Keep the JSON keys, product IDs and the fixed option values in English."
    )


def parse_json_object(raw: str) -> dict[str, Any]:
    """The JSON object in a reply, which may be wrapped in a code fence or a few words."""
    start = raw.find("{")
    if start == -1:
        raise ValueError("The reply contains no JSON object")
    parsed, _ = json.JSONDecoder(strict=False).raw_decode(raw[start:])
    return parsed


def _model(agent_type: str) -> Any:
    from backend.ai.orchestrator.model_registry import ModelRegistry

    model = ModelRegistry.get_model(agent_type)
    if model is None:
        raise ModelUnavailable(agent_type)
    return model


def _monitor(model: Any, feature: str):
    return monitor_llm_call(
        feature=feature, model=getattr(model, "model_name", "unknown"), provider=get_active_provider()
    )


def complete_json(agent_type: str, feature: str, messages: list[BaseMessage], parse: Parser) -> dict[str, Any]:
    model = _model(agent_type)
    with _monitor(model, feature) as ctx:
        response = model.invoke(messages)
        text = str(response.text)
        ctx["record_tokens"](response, input_len=_length(messages), output_len=len(text))
    return parse(parse_json_object(text))


async def stream_json(
    agent_type: str, feature: str, messages: list[BaseMessage], parse: Parser
) -> AsyncGenerator[dict[str, Any], None]:
    """Yield `token` events while the model writes, then one `result` with the parsed object."""
    model = _model(agent_type)
    response, text = None, ""
    with _monitor(model, f"{feature}_stream") as ctx:
        async for chunk in model.astream(messages):
            response = chunk if response is None else response + chunk
            piece = str(chunk.text)
            if piece:
                text += piece
                yield {"type": "token", "text": piece}
        ctx["record_tokens"](response, input_len=_length(messages), output_len=len(text))
    yield {"type": "result", **parse(parse_json_object(text))}


def _length(messages: list[BaseMessage]) -> int:
    return sum(len(str(message.content)) for message in messages)
