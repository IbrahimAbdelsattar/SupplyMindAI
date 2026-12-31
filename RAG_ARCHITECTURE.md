# SupplyMind RAG Architecture: Document Isolation & Filtering

The **Retrieval-Augmented Generation (RAG)** pipeline grounding SupplyMind AI is governed by strict document boundaries. This prevents cross-agent contamination (e.g. preventing Customer Support from accessing internal inventory stock policies).

---

## Ingestion Pipeline

```
Startup, data sync, stock change, retraining, new insight or report
        │
        ▼
   hooks.py (one background thread, in order)
        │
        ▼
   indexing.py (shared documents built from live data and platform_guide.md)
        │
        ▼
   ingestion.py → documents + embeddings (384-dim, paraphrase-multilingual-MiniLM-L12-v2)
        │
        ▼
   SQL Database (SQLite / PostgreSQL) using cosine similarity
```

During ingestion, documents are classified with a `source_type` category matching the origin event:
* `inventory`: One stock profile per product: stock, coverage, reorder point, suggested order, supplier.
* `forecast`: The coming months per product, with the likely range and measured accuracy.
* `insight`: AI insights, private to the user who generated them.
* `report`: The latest report of each kind, private to the user who generated it.
* `mlops`: Model accuracy against the baseline, training date and drift.
* `general`: The platform guide (`knowledge/platform_guide.md`), in English and Arabic.

A document replaces the earlier version with the same owner, type and `source_id`; unchanged text is not embedded again. Shared documents of products that no longer exist are removed. The multilingual model lets Arabic questions find English documents.

---

## Isolated Query Flow (ContextBuilder)

Instead of performing broad queries across all documents, the **ContextBuilder** inside the orchestrator filters searches strictly by permitted document types for the active agent.

```
User Query
    │
    ▼
Orchestration Intent Route (e.g., Inventory)
    │
    ▼
ContextBuilder.get_filtered_context()
    │
    ├─► Enforce filters: document.source_type IN ("inventory", "incident", "recommendation")
    │
    ▼
Semantic Cosine Search (SQL-backed)
    │
    ▼
Grounded Context Chunks + Operational Snapshot
    │
    ▼
LLM Generation (Temperature 0.1)
```

### Document Permissibility Matrix

| Calling Agent | Allowed `source_type` Documents |
|---|---|
| **Inventory Agent** | `["inventory", "incident", "recommendation"]` |
| **Forecast Agent** | `["forecast"]` |
| **Customer Support Agent** | `["general", "insight"]` (No inventory or internal metrics!) |
| **Documentation Agent** | `["general"]` |
| **MLOps Agent** | `["mlops"]` |
| **Report Agent** | `["report"]` |
| **Executive Insights Agent** | `["insight", "report"]` |

---

## Retrieval Parameters & Performance

* **Similarity Threshold**: Search results are filtered to match a cosine similarity threshold of at least `KNOWLEDGE_MATCH_THRESHOLD` (default `0.30`, measured for the default embedding model). When a product is named, everything stored about it qualifies.
* **Match Count Limits**: Documents are capped at `KNOWLEDGE_MATCH_COUNT` (default `8`), each with only its matching passages, to respect token input budgets.
* **Embedding Cache**: Embedding generation is optimized using an in-memory SHA-256 cache, eliminating redundant model evaluations.
* **Groundedness**: If the ContextBuilder returns no matching knowledge docs and there is no operational database snapshot, the answer carries `error: "no_knowledge"` instead of a guess.
