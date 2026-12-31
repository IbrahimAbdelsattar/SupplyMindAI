from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel


class InsightsGeneratePayload(BaseModel):
    product_id: str
    language: Literal["en", "ar"] = "en"


class ChatPayload(BaseModel):
    message: str
    context: Optional[str] = None
    selected_sku: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    selected_sku: Optional[str] = None
