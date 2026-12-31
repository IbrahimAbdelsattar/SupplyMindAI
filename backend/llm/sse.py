"""Server-sent events, as every streaming endpoint sends them.

Events: `status` (progress, with a `code` the UI translates), `token` (text as it is
written), `result` (the final JSON), `error` (with a `code`) and `done` (always last).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, AsyncGenerator

from fastapi.responses import StreamingResponse

from backend.llm.errors import ERROR_MESSAGES, error_code

LOGGER = logging.getLogger(__name__)

# A model can think for longer than browsers and proxies wait on a silent connection.
KEEPALIVE_SECONDS = 10


def sse_event(event_type: str, data: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def _collect(events: AsyncGenerator[dict[str, Any], None], queue: asyncio.Queue[dict[str, Any] | None]) -> None:
    try:
        async for event in events:
            await queue.put(event)
    except Exception as exc:
        # The response has begun, so this is the only way left to report a failure.
        LOGGER.exception("Stream failed: %s", exc)
        code = error_code(exc)
        await queue.put({"type": "error", "code": code, "message": ERROR_MESSAGES[code]})
    finally:
        await events.aclose()
    await queue.put(None)


async def _as_sse(events: AsyncGenerator[dict[str, Any], None]) -> AsyncGenerator[str, None]:
    started = time.monotonic()
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=1)
    producer = asyncio.create_task(_collect(events, queue))
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                yield ": still working\n\n"
                continue
            if event is None:
                break
            yield sse_event(event["type"], {key: value for key, value in event.items() if key != "type"})
    finally:
        producer.cancel()  # the reader has left: stop the model as well
    yield sse_event("done", {"elapsed_ms": round((time.monotonic() - started) * 1000)})


def sse_response(events: AsyncGenerator[dict[str, Any], None]) -> StreamingResponse:
    """Send events to the browser as they happen; the headers keep proxies from holding them back."""
    return StreamingResponse(
        _as_sse(events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
