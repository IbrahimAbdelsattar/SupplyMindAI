"""Builds the shared knowledge documents from live data and keeps them current.

Shared documents hold company-wide facts every signed-in assistant user may see: the
platform guide, one stock profile and one forecast per product, and the model's measured
quality. Text written for one user (insights, reports) is stored as private by the hooks.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import select

from backend.db import KnowledgeDocument
from backend.knowledge.client import knowledge_session
from backend.knowledge.ingestion import delete_documents, ingest_document

LOGGER = logging.getLogger(__name__)

GUIDE_PATH = Path(__file__).with_name("platform_guide.md")
SYSTEM_ORIGIN = "system"
FORECAST_MONTHS = 3


def _index(documents: Iterable[dict[str, Any]], *, kind: str, complete: bool) -> dict[str, int]:
    """Store documents; when the set is complete, drop earlier ones that are not in it.

    Dropping matters for a product that was removed: its old stock level must not stay.
    """
    counts = {"indexed": 0, "unchanged": 0, "failed": 0}
    ids = set()
    for document in documents:
        ids.add(document["source_id"])
        document["metadata"] = {**document.get("metadata", {}), "origin": SYSTEM_ORIGIN, "kind": kind}
        result = ingest_document(**document)
        counts["failed" if result is None else "unchanged" if result["unchanged"] else "indexed"] += 1

    if complete and ids:
        with knowledge_session() as db:
            stored = db.execute(
                select(KnowledgeDocument.id, KnowledgeDocument.source_id, KnowledgeDocument.document_metadata)
                .where(KnowledgeDocument.user_id.is_(None))
            ).all()
        delete_documents([
            row.id for row in stored
            if (row.document_metadata or {}).get("origin") == SYSTEM_ORIGIN
            and (row.document_metadata or {}).get("kind") == kind
            and row.source_id not in ids
        ])
    LOGGER.info("Knowledge index, %s: %s", kind, counts)
    return counts


def _add(*counts: dict[str, int]) -> dict[str, int]:
    return {key: sum(c[key] for c in counts) for key in ("indexed", "unchanged", "failed")}


# -----------------------------------------------------------------------------
# Platform guide
# -----------------------------------------------------------------------------
def guide_documents() -> list[dict[str, Any]]:
    """Each topic of the guide, once in English and once in Arabic."""
    documents = []
    for section in GUIDE_PATH.read_text(encoding="utf-8").split("\n# "):
        heading, _, body = section.removeprefix("# ").strip().partition("\n")
        topic, _, title = (part.strip() for part in heading.partition("|"))
        for language, text in zip(("en", "ar"), body.split("---ar")):
            documents.append({
                "title": f"SupplyMind guide: {title}",
                "content": text.strip(),
                "source_type": "general",
                "source_id": f"guide:{topic}:{language}",
                "metadata": {"language": language},
            })
    return documents


# -----------------------------------------------------------------------------
# Products
# -----------------------------------------------------------------------------
def index_inventory(product_ids: list[str] | None = None) -> dict[str, int]:
    """Stock profile of the given products, or of all of them."""
    from backend.globals import STORE
    from backend.inventory.knowledge_builder import build_inventory_knowledge_document

    everything = product_ids is None
    if everything:
        product_ids = [str(pid) for pid in STORE.products()["product_id"].unique()]
    profiles = [build_inventory_knowledge_document(pid) for pid in product_ids]
    counts = _index(
        (profile.to_document_dict() for profile in profiles if profile is not None),
        kind="inventory",
        complete=everything and None not in profiles,
    )
    counts["failed"] += profiles.count(None)
    return counts


def index_platform_and_inventory() -> dict[str, int]:
    return _add(_index(guide_documents(), kind="guide", complete=True), index_inventory())


# -----------------------------------------------------------------------------
# Forecasts and model quality
# -----------------------------------------------------------------------------
def _forecast_document(product_id: str, name: str, months: list, data_through: str) -> dict[str, Any]:
    lines = [f"Monthly demand forecast for {name} (ID {product_id}), from sales recorded through {data_through}."]
    for month in months:
        line = f"- {month.period}: {month.predicted_demand:,.0f} units"
        if month.demand_low is not None and month.demand_high is not None:
            line += f", likely between {month.demand_low:,.0f} and {month.demand_high:,.0f}"
        lines.append(line)
    if months[0].confidence_level is not None:
        lines.append(f"Forecast accuracy, measured on past months: {months[0].confidence_level:.1f}%")
    if months[0].demand_trend:
        lines.append(f"Demand trend: {months[0].demand_trend}")
    return {
        "title": f"Forecast: {name} ({product_id})",
        "content": "\n".join(lines),
        "source_type": "forecast",
        "source_id": product_id,
        "metadata": {"product_id": product_id},
    }


def index_model() -> dict[str, int]:
    """Forecast of every product and the measured quality of the model behind them."""
    from backend.analytics import load_model_metrics
    from backend.globals import STORE
    from backend.services.monthly_forecast import monthly_predictions
    from backend.tools.mlops_tools import mlops_summary

    data_through = str(load_model_metrics().get("data_through", "an unknown date"))
    documents = []
    for product in STORE.products().to_dict("records"):
        product_id = str(product["product_id"])
        try:
            months = monthly_predictions(product_id, FORECAST_MONTHS)
        except Exception as exc:  # usually a product that has never been sold
            LOGGER.info("No forecast to index for %s: %s", product_id, exc)
            continue
        documents.append(_forecast_document(product_id, str(product.get("product_name", product_id)), months, data_through))

    return _add(
        _index(documents, kind="forecast", complete=True),
        _index(
            [{
                "title": "Forecast model: accuracy, training and data drift",
                "content": mlops_summary(),
                "source_type": "mlops",
                "source_id": "model_status",
            }],
            kind="mlops",
            complete=True,
        ),
    )
