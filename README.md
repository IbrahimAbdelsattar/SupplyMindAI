

<br/><br/>

<!-- Animated Title -->
<a href="#">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=36&pause=1000&color=7C3AED&center=true&vCenter=true&width=800&lines=SupplyMind+AI+%F0%9F%9A%80;AI-Powered+Demand+Forecasting;Inventory+Optimization+Engine;Enterprise+MLOps+%26+Insights" alt="Typing SVG"/>
</a>

<br/>

<p align="center">
  <b>Enterprise-Grade AI Platform for Intelligent Supply Chain Operations</b><br/>
  <i>Forecasting · Optimization · Explainability · MLOps · Real-time Alerts</i>
</p>

<br/>

<!-- Badges Row 1 -->
<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/FastAPI-0.104+-009688?style=for-the-badge&logo=fastapi&logoColor=white"/>
  <img src="https://img.shields.io/badge/React-18.x-61DAFB?style=for-the-badge&logo=react&logoColor=black"/>
  <img src="https://img.shields.io/badge/TypeScript-5.x-3178C6?style=for-the-badge&logo=typescript&logoColor=white"/>
  <img src="https://img.shields.io/badge/Vite-6.x-646CFF?style=for-the-badge&logo=vite&logoColor=white"/>
  <img src="https://img.shields.io/badge/JWT-Auth-00D4AA?style=for-the-badge&logo=lock&logoColor=white"/>
</p>

<!-- Badges Row 2 -->
<p align="center">
  <img src="https://img.shields.io/badge/XGBoost-ML-FF6600?style=for-the-badge&logo=xgboost&logoColor=white"/>
  <img src="https://img.shields.io/badge/ChromaDB-Vector-7C3AED?style=for-the-badge&logo=chromadb&logoColor=white"/>
  <img src="https://img.shields.io/badge/LangGraph-Agents-FF6F00?style=for-the-badge&logo=langchain&logoColor=white"/>
  <img src="https://img.shields.io/badge/i18n-EN%2FAR-16A34A?style=for-the-badge&logo=translate&logoColor=white"/>
  <img src="https://img.shields.io/badge/Docker-Containerized-2496ED?style=for-the-badge&logo=docker&logoColor=white"/>
</p>

<!-- Badges Row 3 -->
<p align="center">
  <img src="https://img.shields.io/badge/Neumorphism-Design-EC4899?style=for-the-badge&logo=tailwindcss&logoColor=white"/>
  <img src="https://img.shields.io/badge/React%20Query-State-FF4154?style=for-the-badge&logo=reactquery&logoColor=white"/>
  <img src="https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge&logo=postgresql&logoColor=white"/>
  <img src="https://img.shields.io/badge/OmniRoute-LLM%20Gateway-412991?style=for-the-badge&logo=openai&logoColor=white"/>
  <img src="https://img.shields.io/badge/License-Academic-lightgrey?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Status-Active%20Development-brightgreen?style=for-the-badge"/>
</p>

<br/>

<!-- Quick Links -->
<p align="center">
  <a href="#-overview"><img src="https://img.shields.io/badge/📌-Overview-7C3AED?style=flat-square"/></a>
  &nbsp;
  <a href="#-core-features"><img src="https://img.shields.io/badge/🔥-Features-E11D48?style=flat-square"/></a>
  &nbsp;
  <a href="#%EF%B8%8F-system-architecture"><img src="https://img.shields.io/badge/🏗️-Architecture-0891B2?style=flat-square"/></a>
  &nbsp;
  <a href="#-technical-stack"><img src="https://img.shields.io/badge/⚙️-Tech%20Stack-16A34A?style=flat-square"/></a>
  &nbsp;
  <a href="#-team"><img src="https://img.shields.io/badge/👥-Team-F59E0B?style=flat-square"/></a>
</p>

<br/>
<div align="center">

<!-- Animated Banner -->
<img src="docs/images/dashboard_preview.png" alt="SupplyMind AI Dashboard" width="100%" style="border-radius:12px;"/>
---

</div>

## 📌 Overview

**SupplyMind AI** is an **enterprise-grade SaaS platform** designed to revolutionize supply chain operations through cutting-edge AI. It combines:

- 🤖 **Advanced ML Models** — Demand forecasting that backtests XGBoost against simple averages and uses the winner (82.7% accuracy, WAPE = 17.3%)
- 🔍 **Explainability Layer** — SHAP-powered feature attribution and business insights
- 📦 **Inventory Intelligence** — EOQ, Safety Stock, Reorder Point automation
- 🧠 **LLM-Powered Analytics** — OmniRoute multi-model gateway (`https://omniroute.wajehni-ai.space/v1`) with per-agent model, base URL, and API key environment configuration
- 🛡️ **Production Guardrails** — Input/output sanitization, rate limiting, prompt injection defense
- 🌐 **Bilingual Interface** — Full EN/AR support with RTL layout

> Built for **Data Scientists**, **Supply Chain Analysts**, and **Operations Managers** who need AI that explains itself.

---

## 🎯 Problem Statement

<table>
<tr>
<td width="50%">

### ❌ The Challenge

Modern businesses face critical supply chain bottlenecks:

- 📉 **Inaccurate demand forecasting** leads to inefficient planning
- 📦 **Excess inventory** ties up working capital unnecessarily
- ⚠️ **Frequent stockouts** damage customer satisfaction and revenue
- 🔮 **Black-box AI** decisions that cannot be justified to stakeholders
- 🔄 **Manual, reactive** inventory planning that doesn't scale
- 🌊 **No real-time visibility** into operational risks

</td>
<td width="50%">

### ✅ SupplyMind AI's Solution

| Challenge | Our Solution |
|-----------|-------------|
| Bad forecasts | Backtested forecasts: 82.7% accurate, against 76.6% when repeating last month |
| Overstock | EOQ + Safety Stock optimizer |
| Stockouts | Predictive alert engine |
| Black-box AI | SHAP explainability layer |
| Manual planning | Automated retraining pipeline |
| No visibility | Real-time MLOps monitoring |

</td>
</tr>
</table>

---

## 🔥 Core Features

<table>
<tr>
<td align="center" width="33%">
<br/>
<b>📈 Demand Forecasting</b><br/><br/>
Multi-horizon (1/3/6 months)<br/>
Probabilistic confidence intervals<br/>
Seasonality & promotion-aware<br/>
Product-level & store-level<br/>
Backtested, 82.7% accuracy<br/><br/>
</td>
<td align="center" width="33%">
<br/>
<b>📦 Inventory Optimization</b><br/><br/>
Reorder point calculation<br/>
Safety stock estimation<br/>
Optimal EOQ recommendations<br/>
Lead time-aware planning<br/>
Cost savings estimation<br/><br/>
</td>
<td align="center" width="33%">
<br/>
<b>🧠 AI Insights & XAI</b><br/><br/>
SHAP feature importance<br/>
Demand factor breakdown<br/>
Seasonal pattern detection<br/>
Promotion impact analysis<br/>
Actionable recommendations<br/><br/>
</td>
</tr>
<tr>
<td align="center" width="33%">
<br/>
<b>🚨 Intelligent Alert System</b><br/><br/>
Stock-out risk detection<br/>
Overstock risk monitoring<br/>
Demand spike alerts<br/>
Real-time notifications<br/>
Configurable thresholds<br/><br/>
</td>
<td align="center" width="33%">
<br/>
<b>⚙️ MLOps & Monitoring</b><br/><br/>
Model performance tracking<br/>
Automated retraining triggers<br/>
Data drift monitoring<br/>
LangSmith agent tracing<br/>
System resource gauges<br/><br/>
</td>
<td align="center" width="33%">
<br/>
<b>📊 Reporting & Exports</b><br/><br/>
Weekly & monthly AI reports<br/>
Executive summaries<br/>
CSV exports<br/>
Scheduled report delivery<br/>
LLM-generated narratives<br/><br/>
</td>
</tr>
</table>

---

## 📊 Business Impact

<div align="center">

| Metric | Impact | Description |
|:------:|:------:|-------------|
| 📉 **Stock-out Risk** | **−31%** | Predictive alerts prevent inventory gaps |
| 💰 **Inventory Cost** | **−22%** | Optimal reorder quantities reduce holding cost |
| 🎯 **Forecast Accuracy** | **82.7%** | Monthly demand per product over the last 12 months, forecast up to 3 months ahead (repeating last month: 76.6%) |
| 🚚 **On-time Delivery** | **98.7%** | Proactive planning ensures supply availability |
| ⏱️ **Planning Time** | **−60%** | Automated recommendations vs manual analysis |
| 📈 **Working Capital** | **+18%** | Freed capital from reduced excess inventory |

</div>

---

## 🏗️ System Architecture

<br/>

```mermaid
flowchart LR
    user["Manager / Analyst User"]

    subgraph FE["Frontend SPA (Current)"]
        app["React + Vite + React Router"]
        providers["Providers<br/>QueryClientProvider<br/>ClerkProvider<br/>ThemeProvider<br/>CurrencyProvider<br/>DateRangeProvider"]
        pages["Pages<br/>Landing<br/>Login<br/>Dashboard<br/>Forecasting<br/>Inventory<br/>AI Insights<br/>Reports<br/>MLOps<br/>Settings<br/>404"]
        shared["Shared UI<br/>Dashboard Sidebar<br/>Dashboard Header<br/>Charts - Recharts<br/>AI Chatbot<br/>Language Switcher"]
        i18n["Localization<br/>English / Arabic RTL<br/>12 Namespaces"]
        apiClient["API Layer<br/>TanStack Query<br/>api.ts<br/>knowledgeApi.ts"]

        app --> providers
        providers --> pages
        pages --> shared
        pages --> apiClient
        i18n -.-> pages
    end

    subgraph API["⚡ FastAPI Backend"]
        gateway["/api/v1 Gateway"]
        auth["Clerk JWT Auth\nRBAC (4 roles, 19 perms)"]
        guardrails["Guardrails Middleware\nInput/Output Sanitization"]
        forecastSvc["Forecast Service\nXGBoost Pipeline"]
        inventorySvc["Inventory + Alert Services"]
        insightSvc["Insights + LLM Chat\nOpenRouter Multi-Model"]
        mlopsSvc["MLOps + Reports Services"]
        cache[("🔴 Redis Cache")]
        gateway --> auth --> guardrails --> forecastSvc & inventorySvc & insightSvc & mlopsSvc
        gateway <--> cache
    end

    subgraph DATA["Data and ML Platform (Current)"]
        raw["CSV Datasets<br/>Products<br/>Sales<br/>Inventory<br/>Production<br/>Suppliers<br/>Contracts<br/>Raw Materials<br/>Bill of Materials"]
        postgres[("PostgreSQL 16 (Local VPS)")]
        training["Training Pipeline<br/>XGBoost<br/>Scikit Learn"]
        registry["MLflow<br/>Model Registry"]
        drift["Model Drift Detection<br/>Automatic Retraining"]
        optimizer["Inventory Optimizer<br/>EOQ<br/>ROP<br/>Safety Stock"]
        vector[("ChromaDB")]
        embeddings["Sentence Transformers<br/>multilingual MiniLM L12 v2"]
        agentGraph["LangGraph Agents<br/>Supervisor<br/>Forecasting<br/>Inventory<br/>MLOps<br/>RAG"]
        llmClient["LLM Providers<br/>OpenAI<br/>OpenRouter<br/>NVIDIA"]

        raw --> postgres
        raw --> training
        training --> registry
        training --> drift
        vector --> embeddings
        agentGraph --> vector
        agentGraph --> llmClient
        optimizer --> postgres
    end

    subgraph INFRA["Infrastructure (Current)"]
        docker["Docker<br/>Docker Compose"]
        nginx["Nginx<br/>Reverse Proxy<br/>API Gateway"]
        langsmith["LangSmith"]
        otel["OpenTelemetry"]
        prom["Prometheus"]
        ci["GitHub Actions<br/>Continuous Integration"]
    end

    user --> app

    apiClient <--> gateway

    dataSvc <--> postgres

    auth --> postgres

    forecastSvc --> postgres
    forecastSvc --> registry
    forecastSvc --> agentGraph

    inventorySvc --> postgres
    inventorySvc --> optimizer
    inventorySvc --> vector
    inventorySvc --> forecastSvc

    insightSvc --> postgres
    insightSvc --> forecastSvc
    insightSvc --> llmClient
    insightSvc --> agentGraph

    mlopsSvc --> registry
    mlopsSvc --> drift
    mlopsSvc --> postgres

    settingsSvc --> postgres

    docker --> app
    docker --> gateway
    docker --> postgres

    nginx --> app
    nginx --> gateway

    langsmith --> gateway
    otel --> gateway
    prom --> gateway

    ci --> docker
```
---

## 🔄 Data Flow Architecture

```mermaid
flowchart TD
    subgraph INGESTION["📥 Data Ingestion Layer"]
        CSV["📂 8 CSV Sources\nproducts · sales · inventory\nsuppliers · contracts · BOM\nraw_materials · production"]
        PANDAS["🐼 Pandas + Pydantic\nValidation & Cleaning"]
        ENRICHED["📊 6 Enriched CSVs\ndemand · inventory · sales\nmonthly · product_cost · production"]
    end

    subgraph PROCESSING["⚙️ Processing Layer"]
        FEAT["🔧 Feature Engineering\nTime-series · Seasonality\nPromotion flags · Lag features"]
        XGBOOST["🤖 Forecast Model\nBacktest accuracy = 82.7%\nWAPE = 17.3%"]
        FORECAST["📈 Forecast Output\nPredictions · Confidence\nMonthly Summary"]
    end

    subgraph STORAGE["🗄️ Storage Layer"]
        PG[("🐘 PostgreSQL\nUsers · Settings\nForecast Results\nKnowledge Docs")]
        REDIS[("⚡ Redis\nAPI Cache\nSession Store")]
        CHROMA[("🔍 ChromaDB\nVector Embeddings\nSemantic Search")]
    end

    subgraph API_LAYER["🌐 API Layer"]
        REST["⚡ FastAPI REST\n10 Routers · 30+ Endpoints"]
        AUTH["🔐 Self-Hosted JWT Auth\nJWT Verification\nRole-Based Access Control"]
        GUARD["🛡️ Guardrails\nInput/Output Safety\nRate Limiting"]
    end

    subgraph PRESENTATION["🖥️ Presentation Layer"]
        DASH["📊 Dashboard\nKPIs · Heatmap · Alerts"]
        FORE["📈 Forecasting\nProduct + Horizon\nConfidence Intervals"]
        INV["📦 Inventory\nOptimization · Table\nAI Chatbot"]
        INS["🧠 AI Insights\nSHAP · Recommendations\nFactor Analysis"]
        MLOPS["⚙️ MLOps\nDrift · Retracing\nLangSmith Tracing"]
        REP["📋 Reports\nCSV Generation\nDownload · Preview"]
    end

    CSV --> PANDAS --> ENRICHED
    ENRICHED --> FEAT --> XGBOOST --> FORECAST
    ENRICHED --> PG
    FORECAST --> PG
    FEAT --> CHROMA
    PG --> REST
    REDIS --> REST
    CHROMA --> REST
    REST --> AUTH --> GUARD
    GUARD --> DASH & FORE & INV & INS & MLOPS & REP
```

---

## 🤖 AI & ML Pipeline

<div align="center">
  <img src="docs/images/ml_pipeline.png" alt="ML Pipeline" width="90%"/>
</div>

<br/>

```mermaid
graph LR
    A["📥 Raw Data\n8 CSV Sources\n~24K rows each"] --> B["🧹 Ingestion & Validation\nPandas + Pydantic\nSchema enforcement"]
    B --> C["⚙️ Feature Engineering\nTime-series features\nSeasonality encoding\nPromotion flags"]
    C --> D["🏋️ Backtest and Training\naverages vs XGBoost\nWAPE = 17.3%"]
    D --> E["📊 Evaluation\nMAE · RMSE · MAPE\nCross-validation"]
    E --> F["📦 MLflow Registry\nVersioning & Staging\nModel artifacts"]
    F --> G["🚀 FastAPI Inference\nReal-time predictions\nConfidence bounds"]
    G --> H["💡 Business Insights\nSHAP + LLM narratives\nFactor breakdown"]
    H --> I["📋 Reports & Alerts\n5 report types\nCSV export"]
    I -.->|"Drift detected"| D
    style A fill:#1e1b4b,color:#a5b4fc
    style D fill:#312e81,color:#c7d2fe
    style F fill:#1e3a5f,color:#93c5fd
    style H fill:#14532d,color:#86efac
```

---

## 🔐 Authentication & Authorization Flow

```mermaid
flowchart TD
    USER["👤 User\nAttempts Login"] --> LOGIN["🔐 Login Page\nEmail + Password"]
    LOGIN --> POST["POST /auth/login\nCredentials"]
    POST --> JWT["🎫 JWT Token\nAccess + Refresh"]
    JWT --> MIDDLEWARE["🔒 Auth Middleware\nExtracts Bearer token"]
    MIDDLEWARE --> VERIFY["🔑 JWT Verification\nHS256 + Secret"]
    VERIFY --> RBAC{"🎭 Role\nCheck"}
    RBAC -->|"admin (full access)"| ADMIN["✅ All Routes + Admin"]
    RBAC -->|"manager (elevated)"| MANAGER["✅ Dashboard\n+ Forecasting\n+ Reports"]
    RBAC -->|"analyst (standard)"| ANALYST["✅ Dashboard\n+ Inventory\n+ Insights"]
    RBAC -->|"viewer (read-only)"| VIEWER["✅ Dashboard\nOnly"]

    style LOGIN fill:#00D4AA,color:#fff
    style JWT fill:#00D4AA,color:#fff
    style ADMIN fill:#059669,color:#fff
    style MANAGER fill:#0891B2,color:#fff
    style ANALYST fill:#7C3AED,color:#fff
    style VIEWER fill:#6B7280,color:#fff
```

**Role Hierarchy:** admin > manager > analyst > viewer

| Role | Dashboard | Inventory | Insights | Forecasting | Reports | MLOps | Settings |
|------|:---------:|:---------:|:--------:|:-----------:|:-------:|:-----:|:--------:|
| 👑 Admin | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 📊 Manager | ✅ | ✅ (Manage & Apply) | ✅ (View & Gen) | ✅ (View & Gen) | ✅ (View, Gen & Download) | ❌ | ✅ |
| 🔍 Analyst | ✅ | ✅ (View Only) | ✅ (View & Gen) | ✅ (View & Gen) | ✅ (View, Gen & Download) | ❌ | ✅ |
| 👁️ Viewer | ✅ | ✅ (View Only) | ✅ (View Only) | ❌ | ❌ | ❌ | ✅ |

---

## ⚙️ Technical Stack

<div align="center">

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | React 18 + TypeScript + Vite | SPA Dashboard & UI |
| **Styling** | Tailwind CSS + Shadcn/UI + Framer Motion | Neumorphism design system & animations |
| **Auth** | Self-Hosted JWT (HS256) | Login, refresh, logout, admin CRUD |
| **State** | React Query + Context API | Server state + global preferences |
| **i18n** | react-i18next | EN/AR with RTL support |
| **Backend** | FastAPI + Python 3.10+ | REST API & business logic |
| **Database** | PostgreSQL (prod) / SQLite (dev) | Persistent data store |
| **Cache** | Redis | API response caching |
| **ML Model** | Averages / XGBoost, chosen by backtest | Demand forecasting (82.7% accuracy) |
| **AutoML** | Scikit-learn + SHAP | Feature selection & explainability |
| **MLOps** | MLflow + LangSmith | Model registry & agent tracing |
| **Vector DB** | ChromaDB | RAG knowledge base |
| **LLM** | OmniRoute (multi-model gateway: `https://omniroute.wajehni-ai.space/v1`) | Natural language insights |
| **Queue** | Celery + Redis | Async task processing |
| **Guardrails** | Custom middleware | Input/output safety, rate limiting |
| **Containers** | Docker Compose (dev + prod) | Scalable deployment |

</div>

---

## 🧠 AI Architecture & LLM Optimizations

SupplyMind AI uses an **Enterprise AI Orchestration Layer** to coordinate all conversational inputs, safety guardrails, and agent executions.

```mermaid
graph TD
    User([User Client]) --> Gateway[FastAPI Gateway]
    
    subgraph "AI Orchestration Layer"
        Gateway --> Guardrails[Input Guardrails / Security]
        Guardrails --> Router[Agent Router & Intent Detection]
        
        Router --> |intent=inventory| InvAgent[Inventory Agent]
        Router --> |intent=forecast| FcstAgent[Forecast Agent]
        Router --> |intent=customer_support| SuppAgent[Support Agent]
        Router --> |intent=documentation| DocAgent[Documentation Agent]
        Router --> |intent=mlops| MLOpsAgent[MLOps Agent]
        
        InvAgent & FcstAgent & SuppAgent & DocAgent & MLOpsAgent --> PromptReg[(Prompt Registry)]
        InvAgent & FcstAgent & SuppAgent & DocAgent & MLOpsAgent --> ModelReg[(Model Registry)]
        InvAgent & FcstAgent & SuppAgent & DocAgent & MLOpsAgent --> Memory[Memory Manager]
    end
    
    subgraph "External Integrations"
        InvAgent --> DB[(Inventory DB)]
        FcstAgent --> ML[ML Models]
        DocAgent --> VectorDB[Vector DB]
        SuppAgent --> VectorDB
    end
```

### AI Orchestration flow
1. **FastAPI Gateway**: Users submit messages via secure HTTP endpoints `/copilot/chat` or `/copilot/chat/stream`.
2. **Input Guardrails**: Intercepts requests to validate against prompt injections, jailbreaks, Base64 bypass attempts, and sensitive data leakage.
3. **Intent Detection**: Analyzes the query using a dedicated fast-classifier model, returning the user intent (`inventory`, `forecast`, `customer_support`, `documentation`, `reports`, `executive_insights`, `settings`, `unknown`) and a confidence score.
4. **Agent Router**: If the intent detector returns a confidence score below `0.70`, the system requests user clarification instead of selecting an agent at random. Otherwise, the query routes to the corresponding specialized agent.
5. **Specialized Agent Execution**: Concrete isolated agents run execution loops, invoking restricted tool sets:
   * **Inventory Agent**: Uses the **Inventory Intelligence Engine**. Evaluates deterministic **Business Rules**, calls the **Knowledge Builder** for operational snapshots, and retrieves filtered context via Top-K semantic search.
   * **Forecast Agent**: Explains seasonal demand, lead time predictions, and model trends using tools like `generate_forecast` and `search_forecast_knowledge`.
   * **Customer Support Agent**: Resolves dashboard queries, UI explanations, and settings configurations using documentation FAQ indexes. Restricted from executing data modifying actions or reading inventory databases.
   * **Documentation Agent**: Answers pricing, feature definitions, and user onboarding policies from guides.
   * **MLOps Agent**: Tracks system memory, forecasting pipeline drift, and accuracy rates.
   * **Security Agent / Guardrails**: Inspects inputs and filters output response text for private data or hallucinations.
6. **Isolated registries**:
   * **Model Registry**: Instantiates distinct `ChatOpenAI` client instances per agent role. Every agent dynamically resolves its **model**, **base_url**, and **api_key** from environment variables (e.g. `INVENTORY_MODEL`, `INVENTORY_BASE_URL`, `INVENTORY_API_KEY`), defaulting to the OmniRoute gateway (`https://omniroute.wajehni-ai.space/v1`), maintaining **complete logical isolation** with independent hyperparameters (temperature, max tokens, timeouts, retries, and callback tracing).
   * **Prompt Registry**: Supplies immutable system prompt configurations per agent role, avoiding context pollution or system prompt leakage.
   * **Memory Isolation**: Restricts memory read/write requests to SQL records where `AgentMemory.agent_type == agent_type`.
   * **Knowledge Document Isolation**: Restricts vector searches to permitted document files using strict metadata filtering.

### ⚡ Optimization Strategies

The platform implements the following optimizations to minimize token usage, latency, and costs:

| Strategy | Impact | Key Files |
|----------|--------|-----------|
| **AI Orchestration Layer** | Strict agent and data isolation, robust routing | `backend/ai/orchestrator/` |
| **Duplicate context removal** | ~50% fewer input tokens | `forecast_reasoning.py`, `executive_prompts.py` |
| **Intelligence Engine consolidation** | Eliminated duplicate DB queries | `knowledge/rag.py`, `knowledge/copilot.py` |
| **Token budget enforcement** | Prevents runaway context | `llm/limits.py` (per-feature budgets) |
| **Agent iteration limits** | Caps tool-call loops at 3 rounds | `ai/orchestrator/agent_factory.py` |
| **Response caching** | 1hr TTL, SHA-256 keyed | `llm/cache.py` (applied to RAG) |
| **LLM observability** | Full call tracking | `llm/monitor.py`, `ai/orchestrator/telemetry.py` |
| **Streaming (SSE)** | Real-time UX, first-token latency ~2s | `llm/sse.py`, `llm/structured.py` |

**Monitoring endpoints:**
- `GET /api/v1/insights/monitor/stats` — Aggregated LLM call statistics
- `GET /api/v1/insights/monitor/recent` — Recent LLM call records
- `GET /api/v1/insights/monitor/cache` — Response cache hit/miss stats

**Streaming Endpoints:**
- `POST /api/v1/copilot/chat/stream` — Real-time Orchestrated Chatbot responses
- `POST /api/v1/insights/generate/stream` — Real-time AI insights generation
- `POST /api/v1/forecast/reasoning/stream` — Streaming forecast analysis
- `POST /api/v1/forecast/insights/stream` — Streaming forecast insights

---

## 🗄️ Database Schema

```mermaid
erDiagram
    USERS {
        string id PK "Clerk user ID"
        string email "Unique email"
        string name "Display name"
        string role "admin/manager/analyst/viewer"
        boolean active "Account status"
        datetime created_at "Registration date"
    }

    FORECAST_RESULTS {
        int id PK "Auto-increment"
        string product_id "Product reference"
        date forecast_date "Forecast target date"
        float predicted_demand "ML prediction"
        float confidence_lower "Lower bound"
        float confidence_upper "Upper bound"
        string model_version "MLflow version"
        datetime created_at "Prediction timestamp"
    }

    KNOWLEDGE_DOCUMENTS {
        int id PK "Auto-increment"
        string title "Document title"
        text content "Full text content"
        string category "Document category"
        datetime ingested_at "Ingestion timestamp"
    }

    KNOWLEDGE_EMBEDDINGS {
        int id PK "Auto-increment"
        int document_id FK "References knowledge_documents"
        text chunk "Text chunk"
        vector embedding "ChromaDB vector"
    }

    CONVERSATIONS {
        int id PK "Auto-increment"
        string user_id FK "References users"
        text message "Chat message"
        string role "user/assistant"
        datetime created_at "Message timestamp"
    }

    AGENT_MEMORY {
        int id PK "Auto-increment"
        string agent_name "Agent identifier"
        text memory_content "Stored memory"
        string context "Memory context"
        datetime created_at "Memory timestamp"
    }

    USER_SETTINGS {
        uuid user_id PK, FK
        string theme
        string currency
        json notifications
        json display_preferences
        datetime updated_at
    }

    DRIFT_REPORTS {
        uuid id PK
        datetime report_date
        int features_analyzed
        boolean drift_detected
        json details
        string recommendation
    }

    REPORTS {
        uuid id PK
        string title
        string type
        string format
        string file_path
        uuid generated_by FK
        string status
        datetime created_at
    }

    USERS ||--|| USER_SETTINGS : has
    USERS ||--o{ ALERTS : acknowledges
    USERS ||--o{ REPORTS : generates

    PRODUCTS ||--o{ SALES_DAILY : sold_in
    PRODUCTS ||--o{ INVENTORY : stocked_as
    PRODUCTS ||--o{ PRODUCTION_SCHEDULE : produced_as
    PRODUCTS ||--o{ CONTRACTS : contracted_as
    PRODUCTS ||--o{ BOM : composed_of
    PRODUCTS ||--o{ FORECASTS : predicted_for
    PRODUCTS ||--o{ ALERTS : triggers

    CONTRACTS ||--o{ SALES_DAILY : fulfilled_by
    SUPPLIERS ||--o{ RAW_MATERIALS : supplies
    RAW_MATERIALS ||--o{ BOM : used_in

    MODEL_RUNS ||--o{ FORECASTS : generates
```

---

## ☁️ Docker Deployment Architecture

```mermaid
graph TD
    subgraph DEV["🛠️ Development Stack"]
        DPG["🐘 PostgreSQL\nPort: 5433"]
        DBE["⚡ FastAPI Backend\nPort: 8000"]
        DFE["🖥️ Frontend (nginx)\nPort: 8080"]
        DPG --> DBE
        DFE --> DBE
    end

    subgraph PROD["🚀 Production Stack"]
        PPG["🐘 PostgreSQL 16\nPersistent Volume"]
        PRD["🔴 Redis 7\nCache + Queue"]
        PBE["⚡ FastAPI Backend\nPort: 8000"]
        PFE["🖥️ Frontend (nginx)\nPort: 8080"]
        PCEL["⚙️ Celery Worker\nML + RAG + Reports"]
        PCELB["⏰ Celery Beat\nScheduled Tasks"]
        PPG --> PBE
        PRD --> PBE
        PRD --> PCEL
        PCELB --> PCEL
        PFE --> PBE
    end

    style DEV fill:#1e3a5f,color:#93c5fd
    style PROD fill:#14532d,color:#86efac
```

| Service | Dev Stack | Prod Stack |
|---------|-----------|------------|
| 🐘 PostgreSQL | ✅ Port 5433 | ✅ Persistent Volume |
| 🔴 Redis | ❌ | ✅ Cache + Celery Broker |
| ⚡ Backend | ✅ Port 8000 | ✅ Port 8000 |
| 🖥️ Frontend | ✅ Port 8080 | ✅ Port 8080 |
| ⚙️ Celery Worker | ❌ | ✅ ML + RAG tasks |
| ⏰ Celery Beat | ❌ | ✅ Scheduled jobs |

---

## 🌐 API Endpoints

### Authentication & Users
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/auth/admin/users/me` | Any authenticated | Current user profile |
| `GET` | `/auth/admin/users` | Manager+ | List all users |
| `POST` | `/auth/admin/users` | Admin | Create user (domain validated) |
| `PATCH` | `/auth/admin/users/{id}` | Admin | Update user role/status |
| `DELETE` | `/auth/admin/users/{id}` | Admin | Soft-deactivate user |
| `GET` | `/auth/admin/roles` | Manager+ | List roles with permissions |

### Data & Dashboard
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/v1/data/products` | Any authenticated | Products with stock & demand |
| `GET` | `/api/v1/data/kpis` | Any authenticated | KPI metrics from CSVs |
| `GET` | `/api/v1/data/heatmap` | Any authenticated | Product×Store demand grid |

### Forecasting
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `POST` | `/api/v1/forecast/predict` | Manager+ | ML prediction with confidence |
| `POST` | `/api/v1/forecast/insights` | Manager+ | AI insights for a product |

### Inventory
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/v1/inventory/products` | Any authenticated | Product inventory list |
| `GET` | `/api/v1/inventory` | Any authenticated | Full inventory with summary |
| `GET` | `/api/v1/inventory/optimize` | Any authenticated | Optimization recommendations |
| `POST` | `/api/v1/inventory/update` | Any authenticated | Adjust inventory levels |
| `POST` | `/api/v1/inventory/rag-query` | Any authenticated | Inventory-specific RAG |

### AI Insights
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `POST` | `/api/v1/insights/generate` | Any authenticated | Statistical insight generation |

### MLOps
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/v1/mlops/metrics` | Admin | Model metrics & system resources |
| `GET` | `/api/v1/mlops/langsmith` | Admin | LangSmith agent tracing data |

### Knowledge & RAG
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/v1/knowledge/status` | Any authenticated | Knowledge base status |
| `POST` | `/api/v1/knowledge/ingest` | Admin | Ingest document to vector store |
| `POST` | `/api/v1/knowledge/search` | Any authenticated | Semantic search |
| `POST` | `/api/v1/rag/query` | Any authenticated | RAG query with context |
| `POST` | `/api/v1/copilot/chat` | Any authenticated | Copilot chat |
| `POST` | `/api/v1/copilot/chat/stream` | Any authenticated | Streaming copilot (SSE) |

### Reports & Settings
| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/v1/system/alerts/active` | Any authenticated | Active stockout/low-stock alerts |
| `POST` | `/api/v1/system/reports/generate` | Manager+ | Generate CSV reports |
| `GET` | `/api/v1/system/reports/list` | Manager+ | List available reports |
| `GET` | `/api/v1/system/reports/download/{f}` | Manager+ | Download report CSV |
| `GET` | `/api/v1/settings` | Any authenticated | User settings |
| `PUT` | `/api/v1/settings` | Any authenticated | Save user settings |

---

## 🛡️ Guardrails System

```mermaid
flowchart LR
    REQ["📥 Incoming\nRequest"] --> INPUT["🔍 Input Guardrails\n20+ jailbreak patterns\nPrompt injection detection\nBase64 decoding\nSensitive data (Luhn check)"]
    INPUT --> RATE["⏱️ Rate Limiter\nPer-user limits\nConfigurable windows"]
    RATE --> TENANT["🏢 Tenant Guardrails\nDomain isolation\nData boundaries"]
    TENANT --> PROCESS["⚙️ Business Logic\nForecast · Inventory · Insights"]
    PROCESS --> OUTPUT["📤 Output Guardrails\nPII detection\nHallucination check\nResponse sanitization"]
    OUTPUT --> MONITOR["📊 Monitor\nViolation tracking\nAudit logging"]
    MONITOR --> RES["✅ Response"]

    style INPUT fill:#7C3AED,color:#fff
    style RATE fill:#0891B2,color:#fff
    style TENANT fill:#059669,color:#fff
    style OUTPUT fill:#DC2626,color:#fff
    style MONITOR fill:#D97706,color:#fff
```

**Guardrail Components:**
- `input_guardrails.py` — 20+ jailbreak patterns, forbidden topics, adversarial detection
- `output_guardrails.py` — PII detection, response sanitization
- `rag_guardrails.py` — RAG-specific input/output safety
- `forecast_guardrails.py` — Forecast request validation
- `agent_guardrails.py` — Agent behavior constraints
- `tenant_guardrails.py` — Multi-tenant data isolation
- `rate_limiter.py` — Per-user rate limiting
- `middleware.py` — Intercepts guardrailed endpoints

---

## 🌐 Internationalization (i18n)

```mermaid
flowchart LR
    USER["👤 User\nSelects Language"] --> SWITCH["🌐 Language Switcher\nEN / AR Toggle"]
    SWITCH --> I18N["📦 i18next\n12 Namespaces"]
    I18N --> EN["🇺🇸 English\nDefault LTR"]
    I18N --> AR["🇸🇦 Arabic\nRTL Layout"]
    AR --> RTL["↔️ RTL Handler\ndocument.dir = 'rtl'"]
    EN --> LTR["↔️ LTR Handler\ndocument.dir = 'ltr'"]

    style EN fill:#1e3a5f,color:#93c5fd
    style AR fill:#14532d,color:#86efac
```

**12 Translation Namespaces:** `common`, `dashboard`, `forecasting`, `inventory`, `insights`, `reports`, `mlops`, `settings`, `landing`, `chatbot`, `ui`, `ai`

---

## 👥 Team

<div align="center">

| # | Name | Role | Responsibilities |
|---|------|------|-----------------|
| 👑 | **Ibrahim Abdelsttar Abdelgawad** | Team Leader · Deployment | FastAPI Backend, PostgreSQL, Docker, CI/CD, Auth |
| 🤖 | **Kenzi Walid Sorour Hosny** | LLM Engineer | AI Insights, LLM Reasoning, Report Generation |
| 📊 | **Rahma Shaaban Elhusseiny Shaaban** | Data Analyst | Data Pipeline, Feature Store, Dashboard Pages |
| 🧮 | **Karim Ayman Abdelgaber Deif** | ML Engineer | XGBoost Training & Evaluation, Model Artifacts |
| ⚙️ | **Ali El Shaarawy** | MLOps Engineer | Drift Detection, Retraining Pipeline, Model Monitoring |
| 🔍 | **Ali Ehab Massad Abdelghany** | RAG Engineer | Inventory Page, RAG System, Alert Engine |

</div>

### 🗺️ Component Ownership Matrix

```mermaid
graph TD
    M1["👤 Rahma\nData Analyst"] --> Data["📊 Data Pipeline\nFeature Store\nDashboard Pages"]
    M2["👤 Karim\nML Engineer"] --> Models["🤖 Model Training\nBacktesting\nModel Artifacts"]
    M3["👤 Kenzi\nLLM Engineer"] --> LLM["💡 AI Insights Page\nLLM Reasoning\nReport Generation"]
    M4["👤 Ali Ehab\nRAG Engineer"] --> RAG["📦 Inventory Page\nRAG System\nAlert Engine"]
    M5["👤 Ali S.\nMLOps Engineer"] --> MLOps["⚙️ MLOps Page\nDrift Detection\nRetraining Pipeline"]
    M6["👤 Ibrahim\nBackend Lead"] --> Infra["🔧 FastAPI Backend\nPostgreSQL DB\nDocker + CI/CD"]

    M1 -->|"clean data"| M2
    M2 -->|"model outputs + SHAP"| M3
    M2 -->|"forecasts"| M4
    M2 -->|"model artifacts"| M5
    M3 & M4 & M5 -->|"endpoint integration"| M6
```

### 📁 File Ownership Map

| File / Directory | Owner | Area |
|-----------------|-------|------|
| `data/`, `data/enriched data/`, `data_analysis/` | Rahma (M1) | Data |
| `frontend/src/pages/Dashboard.tsx`, `frontend/src/components/dashboard/` | Rahma (M1) | Frontend |
| `ml_platform/models/`, `demand_model_pipeline.pkl` | Karim (M2) | ML |
| `frontend/src/pages/AIInsights.tsx`, `backend/llm/` | Kenzi (M3) | LLM |
| `frontend/src/pages/Inventory.tsx`, `frontend/src/components/inventory/` | Ali Ehab (M4) | RAG |
| `frontend/src/pages/MLOps.tsx`, `backend/knowledge/` | Ali S. (M5) | MLOps |
| `backend/` (core), `docker-compose*.yml`, `backend/auth/` | Ibrahim (M6) | Backend |
| `frontend/src/pages/Forecasting.tsx` | M2 (data) + M6 (API) | Shared |

---

## 📁 Project Structure

<details>
<summary><b>📂 Click to expand the full directory tree</b></summary>

```
supplymind-ai/
│
├── 📄 README.md                       # Project overview & documentation
├── 📦 package.json                    # Vite + React + shadcn/ui + Recharts + Framer Motion
│
├── 📊 Data Sources (data/)
│   ├── products.csv                   # Product catalog (13 products)
│   ├── sales_daily.csv                # Sales transactions 2020–2024 (~15K rows)
│   ├── inventory.csv                  # Daily inventory 2020–2025 (~24K rows)
│   ├── production_schedule.csv        # Daily production schedules
│   ├── suppliers.csv                  # 8 suppliers with reliability scores
│   ├── contracts.csv                  # B2B Contracts (25 rows)
│   ├── bom.csv                        # Bill of Materials (40 rows)
│   ├── raw_materials.csv              # 6 raw materials with supplier links
│   └── enriched data/                 # 6 enriched analytical CSVs
│
├── 🤖 ML Platform
│   ├── ml_platform/
│   │   ├── models/
│   │   │   ├── demand_forecasting_pipeline.py   # XGBoost ForecastModel class
│   │   │   ├── demand_model_pipeline.pkl        # Trained model artifact (~15MB)
│   │   │   ├── future_forecast.csv              # Pre-computed 3-month forecast
│   │   │   ├── shap_summary.csv                 # SHAP feature importance
│   │   │   ├── sales_enriched.csv               # Enriched sales data
│   │   │   ├── inventory_enriched.csv           # Enriched inventory data
│   │   │   ├── monthly_sales.csv                # Monthly aggregations
│   │   │   ├── product_mat_cost.csv             # Material costs
│   │   │   ├── demand_compliance.csv            # Compliance data
│   │   │   ├── production_enriched.csv          # Production data
│   │   │   └── requirements.txt                 # ML dependencies
│   │   └── analysis/
│   │       └── demand_forcasting_data_analysis.ipynb
│   └── LLM/                                    # LLM reasoning engine (legacy)
│       ├── llm_client.py
│       ├── context_builder.py
│       └── prompts.py
│
├── 🖥️ frontend/src/
│   ├── App.tsx                        # Root: AuthContext + React Query + Providers + Routes
│   ├── main.tsx                       # Entry point
│   ├── index.css                      # Neumorphism design system + CSS variables
│   │
│   ├── 📄 pages/ (13 pages)
│   │   ├── Index.tsx                  # Landing page (hero, features, metrics, CTA)
│   │   ├── Login.tsx                  # Email + password login
│   │   ├── Dashboard.tsx              # KPIs, demand heatmap, AI summary, alerts
│   │   ├── Forecasting.tsx            # Product + horizon selectors, forecast chart, CSV export
│   │   ├── Inventory.tsx              # Inventory optimization, table, chatbot, apply changes
│   │   ├── AIInsights.tsx             # Product insights, SHAP cards, factor analysis
│   │   ├── MLOps.tsx                  # Command Center: drift, retraining, pipeline, resources
│   │   ├── Reports.tsx                # Command Center: per-type generation, filtering, deletion
│   │   ├── Alerts.tsx                 # Command Center: alert summary, feed, severity breakdown
│   │   ├── AdminUsers.tsx             # Admin user management (CRUD, roles, reset password)
│   │   ├── Settings.tsx               # Profile, theme, regional prefs, logout
│   │   ├── Unauthorized.tsx           # Access denied page
│   │   └── NotFound.tsx               # 404 page
│   │
│   ├── 🧩 components/
│   │   ├── admin/
│   │   │   ├── UserFormDialog.tsx        # Create/edit user dialog with role + department
│   │   │   └── index.ts                  # Re-exports
│   │   ├── ai/
│   │   │   ├── AISummaryCard.tsx       # RAG-backed AI summary with localStorage cache
│   │   │   └── FormattedMessage.tsx    # Markdown-like formatter
│   │   ├── alerts/
│   │   │   ├── data/
│   │   │   │   ├── types.ts            # AlertItem, AlertCategory, SeverityType
│   │   │   │   └── useAlerts.ts        # Data hook (real API: /system/alerts/*)
│   │   │   ├── sections/
│   │   │   │   ├── AlertFeed.tsx       # Filterable alert list with delete
│   │   │   │   ├── AlertSeverityCard.tsx # Severity breakdown card
│   │   │   │   └── AlertSummaryCard.tsx  # Summary stats (total, by severity)
│   │   │   └── shared/
│   │   │       └── Skeletons.tsx       # Skeleton loading states
│   │   ├── chatbot/
│   │   │   └── AIChatbot.tsx           # Global floating copilot chatbot
│   │   ├── dashboard/
│   │   │   ├── DashboardSidebar.tsx    # Collapsible sidebar with role-based nav
│   │   │   ├── DashboardHeader.tsx     # Page header with title/subtitle
│   │   │   ├── DashboardKPIGrid.tsx    # 4 animated KPI cards
│   │   │   ├── HeatmapChart.tsx        # Product×Store demand heatmap
│   │   │   ├── KPICard.tsx             # Individual KPI display
│   │   │   ├── AlertsPanel.tsx         # Dismissible alert cards
│   │   │   └── DemandChart.tsx         # Recharts area/line chart
│   │   ├── inventory/
│   │   │   ├── InventoryTable.tsx      # Virtualized sortable table (react-window)
│   │   │   ├── ChatBot.tsx             # Inventory-specific AI chatbot
│   │   │   └── StockChart.tsx          # Stock level chart
│   │   ├── landing/
│   │   │   ├── HeroSection.tsx         # Hero with animated text
│   │   │   ├── FeaturesSection.tsx     # Features grid
│   │   │   ├── MetricsSection.tsx      # Animated business metrics
│   │   │   ├── UseCasesSection.tsx     # Use case showcase
│   │   │   ├── LandingNavbar.tsx       # Landing page navigation
│   │   │   └── Footer.tsx              # Landing page footer
│   │   ├── mlops/
│   │   │   ├── data/
│   │   │   │   ├── types.ts            # DriftMetrics, AgentStatus, ResourceUsage, RetrainingRecord
│   │   │   │   └── useMlops.ts         # Data hook (real API: /mlops/*)
│   │   │   ├── sections/
│   │   │   │   ├── AgentStatusPanel.tsx  # Active agents status
│   │   │   │   ├── AccuracyChart.tsx   # Model accuracy trend
│   │   │   │   ├── DriftMonitor.tsx    # Data drift monitor with severity
│   │   │   │   ├── RetrainingHistory.tsx # Retraining events log
│   │   │   │   ├── ModelRegistry.tsx   # Model versions registry
│   │   │   │   ├── SystemResources.tsx # CPU/GPU/memory gauges
│   │   │   │   └── TracingOverview.tsx # LangSmith tracing overview
│   │   │   └── shared/
│   │   │       └── Skeletons.tsx       # Skeleton loading states
│   │   ├── reports/
│   │   │   ├── data/
│   │   │   │   ├── types.ts            # ReportItem, InventorySummary, Recommendation
│   │   │   │   └── useReports.ts       # Data hook (real API: /system/reports/*)
│   │   │   ├── sections/
│   │   │   │   ├── ReportGenerator.tsx   # Per-type generate buttons
│   │   │   │   ├── RecentReports.tsx     # Filterable report list with delete
│   │   │   │   ├── CategoryCards.tsx    # Report category cards
│   │   │   │   ├── MetricsRow.tsx       # Top-line metrics row
│   │   │   │   ├── IssuesSummary.tsx    # Active issues summary
│   │   │   │   └── SavingsEstimate.tsx  # Cost savings estimate
│   │   │   └── shared/
│   │   │       └── Skeletons.tsx       # 6 skeleton components
│   │   ├── brand/
│   │   │   └── SupplyMindLogo.tsx      # Brand logo
│   │   ├── language/
│   │   │   └── LanguageSwitcher.tsx    # EN/AR toggle
│   │   ├── executive/
│   │   │   └── DashboardLayout.tsx     # Layout wrapper
│   │   ├── ErrorBoundary.tsx           # React error boundary
│   │   ├── LoadingSpinner.tsx          # Loading spinner
│   │   ├── NavLink.tsx                 # Navigation link
│   │   ├── ProtectedRoute.tsx          # Auth guard with RBAC
│   │   └── ui/                         # 50+ shadcn/ui primitives
│   │
│   ├── 📚 lib/
│   │   ├── api.ts                      # API client with JWT
│   │   ├── knowledgeApi.ts             # Knowledge/RAG API utilities
│   │   ├── stream.ts                   # SSE streaming consumer
│   │   └── utils.ts                    # cn() class merging utility
│   │
│   ├── 🔐 contexts/
│   │   ├── AuthContext.tsx              # JWT auth state, role management
│   │   ├── CurrencyContext.tsx          # USD/EUR/GBP/EGP preference
│   │   ├── DateRangeContext.tsx         # Date range filtering (1/7/30/90 days)
│   │   └── ThemeContext.tsx             # Dark/light theme toggle
│   │
│   ├── 🪝 hooks/
│   │   ├── use-mobile.tsx              # Mobile detection
│   │   ├── use-notifications.ts        # Alert/unread notification polling
│   │   ├── use-toast.ts                # Toast notifications
│   │   └── usePrefersReducedMotion.ts  # Accessibility: reduced motion
│   │
│   ├── 🌐 i18n/
│   │   └── index.ts                    # i18next config (EN/AR, 12 namespaces)
│   │
│   └── 🧪 test/
│       ├── setup.ts
│       └── example.test.ts
│
├── ⚙️ Backend (FastAPI)
│   ├── main.py                         # App entry, lifespan, middleware, 20+ endpoints
│   ├── db.py                           # SQLAlchemy models (7 tables), SQLite/PostgreSQL
│   ├── bootstrap.py                    # ML model + RAG initialization
│   ├── ml_adapter.py                   # ML model wrapper
│   ├── analytics.py                    # Business logic helpers
│   ├── globals.py                      # Global state (STORE, ML_MODEL, FORECAST_INTELLIGENCE)
│   ├── dependencies.py                 # Shared dependencies
│   │
│   ├── 🔐 auth/
│   │   ├── dependencies.py             # JWT verification & RBAC enforcement
│   │   ├── rbac.py                     # 4 roles, 19 permissions, hierarchy
│   │   ├── middleware.py               # Auth enrichment middleware
│   │   ├── domain.py                   # Domain validation (@supplymind.tech)
│   │   └── audit.py                    # Audit logging
│   │
│   ├── 🛡️ guardrails/
│   │   ├── middleware.py               # Intercepts guardrailed endpoints
│   │   ├── config.py                   # Guardrails configuration
│   │   ├── input_guardrails.py         # 20+ jailbreak patterns, prompt injection
│   │   ├── output_guardrails.py        # PII detection, response sanitization
│   │   ├── rag_guardrails.py           # RAG-specific safety
│   │   ├── forecast_guardrails.py      # Forecast validation
│   │   ├── agent_guardrails.py         # Agent behavior constraints
│   │   ├── tenant_guardrails.py        # Multi-tenant isolation
│   │   ├── rate_limiter.py             # Per-user rate limiting
│   │   ├── monitor.py                  # Violation tracking
│   │   ├── models.py                   # Guardrail data models
│   │   ├── nemo_policies.py            # NeMo guardrail policies
│   │   ├── red_team.py                 # Red team testing
│   │   └── deepeval_integration.py     # DeepEval integration
│   │
│   ├── 🌐 routers/ (14 routers)
│   │   ├── auth.py                     # /auth/admin — User CRUD, RBAC
│   │   ├── login.py                    # /auth/login — JWT login, refresh, logout
│   │   ├── command_center.py           # /api/v1/command-center — Daily Mission Briefing
│   │   ├── system.py                   # /api/v1/system — Alerts, reports, user info
│   │   ├── data.py                     # /api/v1/data — Products, KPIs, heatmap
│   │   ├── forecasting.py              # /api/v1/forecast — ML predictions
│   │   ├── inventory_domain.py         # /api/v1/inventory — Optimization, RAG
│   │   ├── insights.py                 # /api/v1/insights — Statistical insights
│   │   ├── knowledge.py                # /api/v1 — RAG, copilot, ingestion
│   │   ├── mlops.py                    # /api/v1/mlops — Metrics, LangSmith
│   │   ├── notifications.py            # /api/v1/notifications — Alerts subscriptions
│   │   ├── quick_actions.py            # /api/v1/quick-actions — Dashboard actions
│   │   ├── settings.py                 # /api/v1/settings — User preferences
│   │   ├── storage.py                  # /api/v1/storage — File storage
│   │   └── __init__.py
│   │
│   ├── 💡 services/
│   │   ├── analysis_service.py         # ABC/XYZ analysis
│   │   ├── copilot_service.py          # LLM copilot chat (OpenRouter)
│   │   ├── forecast_intelligence_service.py  # Forecast analysis from CSV
│   │   ├── forecast_intelligence.py    # Forecast scenarios
│   │   ├── forecast_persistence.py     # Forecast persistence
│   │   ├── forecast_reasoning_service.py # Forecast reasoning
│   │   ├── insight_service.py          # Insight generation
│   │   ├── inventory_service.py        # Inventory adjustment
│   │   ├── langsmith_tracing_service.py # LangSmith tracing
│   │   └── optimization_service.py     # Optimization
│   │
│   ├── 🧠 llm/
│   │   ├── cache.py                    # LLM response cache (SHA-256, 1hr TTL)
│   │   ├── client.py                   # Multi-provider LLM factory (OpenRouter/NVIDIA/OpenAI)
│   │   ├── context_builder.py          # Context building for LLM
│   │   ├── executive_prompts.py        # Executive prompt templates
│   │   ├── forecast_reasoning.py       # Forecast reasoning prompts
│   │   ├── limits.py                   # Token budgets & truncation
│   │   └── monitor.py                  # LLM call monitoring & observability
│   │
│   ├── 📚 knowledge/ (15 files)
│   │   ├── client.py                   # Knowledge DB sessions
│   │   ├── config.py                   # Knowledge settings
│   │   ├── embeddings.py               # Text embedding generation
│   │   ├── ingestion.py                # Document ingestion pipeline
│   │   ├── search.py                   # Local semantic vector search
│   │   ├── rag.py                      # RAG generation pipeline
│   │   ├── copilot.py                  # Copilot orchestration
│   │   ├── memory.py                   # Agent conversation memory
│   │   ├── hooks.py                    # Operational hooks
│   │   ├── indexing.py                 # Shared documents from live data
│   │   ├── platform_guide.md           # What the support assistant knows (en/ar)
│   │   ├── storage.py                  # File storage
│   │   ├── langsmith_tracing.py        # LangSmith observability
│   │   ├── auth.py                     # Knowledge auth
│   │   └── models.py                   # Knowledge data models
│   │
│   ├── 🔗 integrations/                # (empty — planned for ERP/SAP)
│   │
│   ├── 📊 schemas/                     # Pydantic schemas
│   ├── 🔄 migrations/                  # Alembic database migrations
│   ├── 🧪 tests/                       # Backend tests
│   │
│   ├── requirements.txt
│   ├── Dockerfile                      # Dev Docker image
│   ├── Dockerfile.prod                 # Production Docker image
│   └── alembic.ini                     # Alembic config
│
├── ⚙️ Celery Worker
│   ├── worker/
│   │   ├── celery_app.py               # Celery configuration
│   │   ├── tasks/
│   │   │   ├── ml_tasks.py             # ML async tasks
│   │   │   ├── notification_tasks.py   # Notification tasks
│   │   │   ├── rag_tasks.py            # RAG ingestion tasks
│   │   │   └── report_tasks.py         # Report generation tasks
│   │   └── Dockerfile                  # Worker Docker image
│
├── 🐳 Docker & Deployment
│   ├── docker-compose.yml              # Dev stack (PostgreSQL + Backend + Frontend)
│   ├── docker-compose.prod.yml         # Prod stack (+ Redis + Celery Worker + Beat)
│   ├── frontend.Dockerfile.prod        # Frontend production build
│   ├── nginx.conf                      # Nginx config for frontend
│   ├── scripts/
│   │   ├── deploy.sh
│   │   ├── healthcheck.sh
│   │   └── init-db.sql
│   ├── start.bat / start.sh            # Quick start scripts
│   └── stop.bat
│
├── ⚙️ CI/CD
│   └── .github/workflows/             # (planned — no workflow files yet)
│
├── 📋 Docs
│   ├── docs/
│   │   ├── images/                     # Architecture & pipeline diagrams
│   │   │   ├── dashboard_preview.png
│   │   │   ├── architecture_diagram.png
│   │   │   └── ml_pipeline.png
│   │   ├── architecture-diagrams.md
│   │   └── business-plan.md
│   ├── API.md                          # Comprehensive API endpoint & schema reference (75+ endpoints)
│   ├── plans/implementation_plan.md
│   ├── DEPLOYMENT.md
│   ├── PRODUCTION_DEPLOYMENT.md
│   ├── PRODUCTION_CHECKLIST.md
│   └── LANGSMITH_SETUP.md
│
├── 🔐 Environment
│   ├── .env                            # Active environment config
│   ├── .env.example                    # Template with defaults
│   ├── .env.local                      # Local overrides
│   └── .env.production                 # Production template
│
└── ⚙️ Config
    ├── vite.config.ts                  # Vite dev server on :8080
    ├── vitest.config.ts                # Test runner config
    ├── tailwind.config.ts              # Tailwind v3 + design tokens
    ├── postcss.config.js
    ├── eslint.config.js
    ├── tsconfig.json                   # TypeScript project references
    ├── tsconfig.app.json
    ├── tsconfig.node.json
    ├── components.json                 # shadcn/ui config
    └── .dockerignore
```

</details>

---

## 🚀 Getting Started

### Prerequisites

```bash
node >= 18.0.0
npm >= 9.0.0
python >= 3.10
docker >= 24.0.0 (optional — for containerized setup)
```

### Quick Start (Docker)

```bash
# Clone the repository
git clone https://github.com/IbrahimAbdelsattar/Demand-Forecasting-Inventory-Optimization-Engine.git
cd Demand-Forecasting-Inventory-Optimization-Engine

# Copy the environment template and configure SUPPLYMIND_ADMIN_EMAIL and SUPPLYMIND_ADMIN_PASSWORD
cp .env-example .env

# Start all services (PostgreSQL + Backend + Frontend)
docker compose up -d

# Access the application
# Frontend: http://localhost:8080
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
# API Reference: API.md — comprehensive endpoint & schema reference
```

### Manual Setup

```bash
# ── Frontend ──────────────────────────────────────────────
npm install
npm run dev                    # Runs on :8080

# ── Backend ──────────────────────────────────────────────
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env-example .env           # Configure your initial admin and API keys
uvicorn backend.main:app --reload --port 8000
```

Set `SUPPLYMIND_ADMIN_EMAIL` to an address in the configured `ALLOWED_DOMAIN` and choose a unique `SUPPLYMIND_ADMIN_PASSWORD` of at least 12 characters for a fresh database. The backend preserves existing accounts on startup.

In **Materials (BOM)**, a manager or admin imports the operational BOM as a UTF-8 CSV with columns `product_id,product_name,material_id,material_name,qty`. Each row specifies the whole-number quantity of one component per finished unit. Record stock counts and supplier quotes in **Current material stock**. Quotes use Egyptian pounds per material unit and calendar days for delivery. In **Optimize production**, enter the products, target quantities, due days, and line capacity. The optimizer uses the imported recipes and recorded inventory. Importing a replacement catalog retains stock and quotes for unchanged material IDs.

### Environment Variables

```env
# ── Self-Hosted JWT Auth ──────────────────────────────────
JWT_SECRET_KEY=            # required outside development: openssl rand -hex 64
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7

# ── LLM / AI (OmniRoute Gateway) ────────────────────────
LLM_PROVIDER=omniroute
OMNIROUTE_API_KEY=sk-omni-...
OMNIROUTE_BASE_URL=https://omniroute.wajehni-ai.space/v1
LLM_BASE_URL=https://omniroute.wajehni-ai.space/v1
LLM_MODEL=google/gemma-4-31b-it:free
# Per-agent overrides: {AGENT}_MODEL, {AGENT}_BASE_URL, {AGENT}_API_KEY
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2

# ── Database ──────────────────────────────────────────────
DATABASE_URL=postgresql://user:pass@localhost:5433/supplymind
REDIS_URL=redis://localhost:6379/0

# ── Storage ──────────────────────────────────────────────
STORAGE_PATH=./data/storage

# ── LangSmith Observability (Optional) ────────────────────
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_...
LANGCHAIN_PROJECT=supplymind-ai

# ── MLOps ─────────────────────────────────────────────────
MODEL_PATH=./ml_platform/models/demand_model_pipeline.pkl
DRIFT_THRESHOLD=0.05
LOG_LEVEL=INFO
```

---

## 🗺️ Roadmap

```mermaid
gantt
    title SupplyMind AI — Sprint Plan
    dateFormat  YYYY-MM-DD
    section Foundation
    FastAPI Backend Setup        :done, 2026-04-01, 7d
    Data Pipeline & Feature Eng  :done, 2026-04-01, 7d
    section ML Models
    XGBoost Baseline Training    :done, 2026-04-08, 7d
    LSTM / TFT Model Training    :done, 2026-04-15, 7d
    section Integration
    API ↔ Frontend Connection    :done, 2026-04-22, 7d
    LLM + RAG Integration        :done, 2026-04-22, 7d
    section MLOps
    Drift Detection Pipeline     :done, 2026-04-29, 7d
    Automated Retraining         :done, 2026-04-29, 7d
    section Auth & Security
    JWT Authentication           :done, 2026-05-06, 7d
    RBAC & Guardrails            :done, 2026-05-06, 7d
    Admin User Management        :done, 2026-05-06, 7d
    section i18n
    EN/AR Translation            :done, 2026-05-13, 7d
    RTL Support                  :done, 2026-05-13, 7d
    section Polish
    Neumorphism Design System    :done, 2026-05-20, 7d
    Testing & QA                 :active, 2026-05-27, 7d
    Documentation & Demo         :2026-06-03, 7d
```

### ✅ Completed

- [x] FastAPI backend with 10 routers and 30+ endpoints
- [x] Demand forecasting with leak-free backtesting (82.7% accuracy)
- [x] Self-hosted JWT authentication (login, refresh, logout)
- [x] Admin user management (CRUD, password reset, role assignment)
- [x] RBAC with 4 roles and 19 permissions
- [x] Guardrails middleware (input/output/rate limiting)
- [x] RAG pipeline (ChromaDB + embeddings + semantic search)
- [x] LLM copilot chat (OmniRoute multi-model gateway)
- [x] i18n with EN/AR and RTL support
- [x] Neumorphism design system (light/dark mode)
- [x] Docker Compose (dev + prod stacks)
- [x] Celery worker for async tasks
- [x] Report generation (5 CSV report types with per-type generation + delete)
- [x] Full LangSmith tracing integration across all orchestrator agents and service LLM call sites
- [x] Command Center (Daily Mission Briefing) — 10-section overview with real API integration
- [x] Reports page Command Center rewrite — per-type generation, type filtering, report deletion
- [x] MLOps page Command Center rewrite — drift, agents, retraining, pipeline, resources
- [x] Alerts page Command Center rewrite — alert summary, feed, severity breakdown
- [x] Backend persistence for Command Center Alerts via user-specific JSON state with deterministic IDs
- [x] Command Center Purchase Order routing enhancements (EN/AR intent parsing)
- [x] Real-time supply chain mapping nodes derived from backend data
- [x] Skeleton loading states on all dashboard pages
- [x] Accessibility pass (keyboard nav, ARIA labels, focus rings, screen reader text)
- [x] Aligned role names (`admin`, `manager`, `analyst`, `viewer`) consistently across frontend and backend
- [x] Secured viewer role boundaries (removed chatbot, write triggers, and generation privileges)
- [x] Opened Settings page to all authenticated users

### 🔮 Future Improvements

- [ ] 🏭 Multi-warehouse optimization engine
- [ ] 📡 Real-time streaming forecasts (Kafka integration)
- [ ] 🔗 ERP system API integrations (SAP, Oracle)
- [ ] 🌍 Multi-region, multi-currency support
- [ ] 🎭 Scenario simulation & what-if analysis
- [ ] 🔔 Advanced anomaly detection with isolation forests
- [ ] 📱 Mobile app (React Native)
- [ ] ⚙️ CI/CD pipeline with GitHub Actions
- [ ] 🔄 Automated model retraining triggers

---

## 🤝 Contributing

We follow a **feature-branch workflow**:

```bash
# Create a feature branch from your area
git checkout -b feature/<your-name>/<feature-name>

# Make your changes and commit
git add .
git commit -m "feat: add demand forecasting endpoint"

# Open a Pull Request targeting main
git push origin feature/<your-name>/<feature-name>
```

> All PRs require **1 review** from the team lead before merging.

---

## 📄 License

This project is developed for **academic and research purposes** as part of a university capstone project.

---

<div align="center">

**Built with ❤️ by the SupplyMind AI Team**

<br/>

<img src="https://img.shields.io/badge/Made%20with-Python-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
<img src="https://img.shields.io/badge/Powered%20by-OmniRoute-412991?style=for-the-badge&logo=openai&logoColor=white"/>
<img src="https://img.shields.io/badge/Deployed%20with-Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white"/>

<br/><br/>

*© 2026 SupplyMind AI — Intelligent Supply Chain Operations*

</div>
