"""Batch embedding generation with in-memory cache."""

from __future__ import annotations

import hashlib
import logging
import os
import time
from collections import OrderedDict
from threading import Lock
from typing import Any, Sequence

from backend.knowledge.config import get_knowledge_settings

LOGGER = logging.getLogger(__name__)

# Force single-threaded execution for embedding generation to avoid
# sentence-transformers/transformers/rayon thread-pool initialization panics.
# These must be set before importing SentenceTransformer.
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
os.environ.setdefault("RAYON_NUM_THREADS", "1")

MAX_CACHED_VECTORS = 5000
RETRY_LOAD_AFTER_SECONDS = 60


class EmbeddingsUnavailable(RuntimeError):
    """The embedding model is not installed or could not be downloaded."""


_embed_lock = Lock()
_cache_lock = Lock()
_cache: OrderedDict[str, list[float]] = OrderedDict()
_model: Any = None
_load_failed_at: float | None = None


def _get_model() -> Any:
    """Load the model once. Callers must hold _embed_lock.

    After a failure, later calls fail at once for a minute instead of each waiting for
    the download to time out again.
    """
    global _model, _load_failed_at
    if _model is not None:
        return _model
    if _load_failed_at is not None and time.monotonic() - _load_failed_at < RETRY_LOAD_AFTER_SECONDS:
        raise EmbeddingsUnavailable("The embedding model failed to load less than a minute ago")
    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(get_knowledge_settings().embedding_model)
    except Exception as exc:
        _load_failed_at = time.monotonic()
        LOGGER.error("Embedding model load failed: %s", exc)
        raise EmbeddingsUnavailable(str(exc)) from exc
    return _model


def _cache_key(text: str) -> str:
    raw = f"{get_knowledge_settings().embedding_model}:{text}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _cached(key: str) -> list[float] | None:
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
        return _cache.get(key)


def _remember(key: str, vector: list[float]) -> None:
    with _cache_lock:
        _cache[key] = vector
        while len(_cache) > MAX_CACHED_VECTORS:
            _cache.popitem(last=False)


def embed_text(text: str) -> list[float]:
    return embed_texts_batch([text])[0]


def embed_texts_batch(texts: Sequence[str]) -> list[list[float]]:
    keys = [_cache_key(text) for text in texts]
    vectors = {key: _cached(key) for key in keys}
    missing = {key: text for key, text in zip(keys, texts) if vectors[key] is None}
    if missing:
        with _embed_lock:
            encoded = _get_model().encode(
                list(missing.values()),
                normalize_embeddings=True,
                batch_size=max(1, get_knowledge_settings().batch_embed_size),
                show_progress_bar=False,
            )
        for key, vector in zip(missing, encoded):
            vectors[key] = vector.tolist()
            _remember(key, vectors[key])
    return [vectors[key] for key in keys]


def chunk_text(content: str, max_chars: int = 800) -> list[str]:
    content = content.strip()
    if len(content) <= max_chars:
        return [content] if content else []

    chunks: list[str] = []
    start = 0
    while start < len(content):
        end = min(len(content), start + max_chars)
        if end < len(content):
            break_at = content.rfind("\n", start, end)
            if break_at > start:
                end = break_at
        piece = content[start:end].strip()
        if piece:
            chunks.append(piece)
        start = end
    return chunks
