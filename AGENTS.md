# Agent Guidelines for SupplyMind AI

## Project Overview
SupplyMind AI is an AI-powered demand forecasting and inventory optimization platform. It features a Neumorphism Design System with a professional dark mode and premium animations following Emil Design Engineering principles.

## Technology Stack
- **Frontend:** React + TypeScript + Vite
- **Styling:** Tailwind CSS + shadcn/ui
- **Animation:** Framer Motion (Emil Design principles)
- **State:** React Query + Context API
- **Router:** React Router DOM
- **Auth:** Self-hosted JWT (HS256 with refresh tokens)
- **Charts:** Recharts
- **i18n:** react-i18next (EN / AR with RTL support)

## Design System

### Neumorphism Design System
We use a soft 3D aesthetic with raised/inset elements.

**Light Mode:**
- Raised: `box-shadow: 6px 6px 10px rgba(163,177,198,0.40), -6px -6px 10px rgba(255,255,255,0.75)`
- Inset (Basin): `box-shadow: inset 4px 4px 6px rgba(163,177,198,0.30), inset -4px -4px 6px rgba(255,255,255,0.65)`
- Surfaces: Pure white (#FFFFFF)

**Dark Mode:**
- Raised: `box-shadow: 5px 5px 10px rgba(5,7,15,0.65), -5px -5px 10px rgba(30,42,75,0.45)`
- Inset (Basin): `box-shadow: inset 4px 4px 8px rgba(0,0,0,0.55), inset -4px -4px 8px rgba(30,42,75,0.30)`
- Surfaces: Deep navy (#121A2B)
- Accents: Electric blue + teal gradient glows on primary elements

### Tailwind Classes (Neumorphism)
Use these utility classes for consistent neumorphism:
- `.neu-card` — Card with raised shadow
- `.neu-btn` — Raised button
- `.neu-basin` — Inset/contained element
- `.neu-glow` — Primary CTA with gradient + glow
- `.neu-surface` — Dark-only elevated surface
- `.neu-lift` — Dark-only hover lift effect
- `.neu-focus` — Focus ring

### Accessibility
- **prefers-reduced-motion:** All animations respect this media query
- **Touch devices:** Hover effects are gated behind `@media (hover: hover)`
- **Color contrast:** All text passes WCAG AA in both light and dark modes
- **RTL support:** Arabic language direction is handled via `document.dir`

## Animation Principles (Emil Design)
- **Easing:**
  - `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` — UI interactions
  - `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)` — Movement on screen
  - `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)` — Drawers/modals
  - `--ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1)` — Playful elements
- **Spring Configs:**
  - `SPRING_SUBTLE: { type: 'spring', duration: 0.5, bounce: 0.15 }`
  - `SPRING_NORMAL: { type: 'spring', duration: 0.5, bounce: 0.2 }`
  - `SPRING_LIVELY: { type: 'spring', duration: 0.6, bounce: 0.3 }`
- **Durations:**
  - Button press: 160ms
  - Tooltips/small popovers: 125-200ms
  - Dropdowns: 150-250ms
  - Modals/drawers: 200-500ms
  - Stagger: 50-80ms per item
- **Critical Rules:**
  - Never use `ease-in` for UI animations (feels sluggish)
  - Never scale from `scale(0)` — start from `scale(0.95)` + opacity
  - Use custom easing curves — default CSS easings are too weak
  - UI animations should stay under 300ms
  - Keyboard-initiated actions: NO animation
  - Use CSS transitions over keyframes for rapid UI state changes

## Component Conventions
- Use shadcn/ui components as base, extending with `.neu-*` classes
- Button components include `active:scale-[0.97]` for press feedback
- Card components use `.neu-card` for consistent shadow
- Form inputs use `.neu-basin` for inset appearance in light mode
- Protected pages use `<ProtectedRoute>` wrapper with `requiredRole` prop

## File Structure
- `src/components/ui/` — shadcn/ui base components
- `src/components/landing/` — Landing page sections
- `src/components/dashboard/` — Dashboard widgets
- `src/components/brand/` — Brand assets (logo, etc.)
- `src/components/ai/` — AI-related components (summary, formatted messages)
- `src/components/admin/` — Admin components (UserFormDialog)
- `src/components/chatbot/` — Floating chatbot widget
- `src/components/inventory/` — Inventory-specific components
- `src/components/mlops/` — MLOps monitoring components
- `src/components/language/` — Language switcher
- `src/contexts/` — React contexts (Theme, Currency, DateRange, Auth)
- `src/lib/animations.ts` — Animation utilities and constants
- `src/lib/api.ts` — API client with JWT (auto-adds Bearer token, skips prefix for /auth)
- `src/lib/knowledgeApi.ts` — RAG/Copilot API client
- `src/lib/auth.ts` — JWT token helper (standalone, no circular import)
- `src/pages/` — Route-level pages (13 pages)

## Important Notes
- **index.css** is the central style file containing the Neumorphism system, CSS variables, and animations
- Theme toggle is managed in `src/contexts/ThemeContext.tsx`
- Dark mode uses `html.dark` class added by ThemeContext
- Chart gradients: use `hsl(var(--primary))` for consistent theme
- Always test both light and dark modes when making UI changes
- Always test with `prefers-reduced-motion: reduce` enabled
- i18n translation files live in `locales/{en,ar}/*.json` — 12 namespaces per locale
- RTL is handled automatically via `i18n.on("languageChanged")` setting `document.dir`

## LLM Optimizations

### Token & Context Management
- **`backend/llm/limits.py`**: `approx_tokens()` (~4 chars/token), `truncate_to_budget()` (line-boundary safe), per-feature budgets via `TOKEN_BUDGETS` dict, output caps via `OUTPUT_TOKEN_LIMITS` dict
- Per-feature input budgets: copilot 6K, forecast 8K, insights 10K, RAG 6K, platform_guide 4K
- Output token limits: copilot 512, forecast_reasoning 1024, ai_insights 2048, RAG 512
- Context only in system prompt (not duplicated in human message) — ~50% input token savings

### Prompt Compression
- Executive prompts compressed ~40-60% (removed verbose boilerplate, kept essential instructions)
- RAG prompt reduced to 1 sentence: `GROUNDED_SYSTEM`
- Copilot system prompt compressed to 5 short rules

### Agent Iteration Limits
- `backend/agents/state.py`: `MAX_TOOL_ROUNDS = 4`, `tool_call_count: int` in state
- `copilot_graph.py`: `_route_after_copilot()` forces END at max rounds
- `graph.py`: `tool_node_with_count()` wrapper increments count; `agent_router()` checks limit
- `copilot_graph.py`: System prompt instructs "Limit yourself to at most 3 tool calls"
- `recursion_limit=20` on `copilot_graph.invoke()` to prevent infinite loops

### Response Caching
- `backend/llm/cache.py`: Thread-safe in-memory LLM response cache with TTL (default 1hr)
- Cache key = SHA-256(feature + messages + extra context)
- Disabled via `LLM_CACHE_ENABLED=false`
- Stats endpoint: `GET /api/v1/insights/monitor/cache`
- Applied to RAG queries (most repeated call site)

### LLM Observability
- `backend/llm/monitor.py`: `LLMMonitor` class with per-feature stats, `monitor_llm_call()` context manager
- Endpoints: `GET /api/v1/insights/monitor/stats`, `/monitor/recent`, `/monitor/cache`
- All LLM calls wrapped with monitoring: forecast_reasoning, insight_service, rag, copilot_service, copilot_graph

### Duplicate Cleanup
- `backend/services/rag_service.py` deleted (dead code; `knowledge/rag.py` is canonical)
- `knowledge/copilot.py`: Removed redundant 6-source semantic_search calls (already done by `rag_query()`)

### Streaming (SSE)
- `backend/llm/sse.py`: `sse_response(events)` is the only way to stream. `events` yields dicts with a `type`:
  `status` (`code` + English `message`), `token` (`text`), `result` (final JSON), `error` (`code` + `message`).
  It adds `done` with `elapsed_ms`, sends a comment every 10 s while the model thinks, and stops the model when the reader leaves
- Streams are native `astream()`; database, SHAP and tool work goes through `asyncio.to_thread()`. Never block in an `async def`
- Error codes live in `backend/llm/errors.py` (`blocked`, `unavailable`, `failed`). Never put an exception's text in a response; the UI translates `ai:errors.<code>` and `ai:status.<code>`
- `backend/llm/structured.py`: `complete_json()` / `stream_json()` for calls whose answer is one JSON object
- `GuardrailsMiddleware` must pass `text/event-stream` through untouched; `StreamGate` (`ai/orchestrator/response_validator.py`) holds back secrets in streamed chat instead
- Frontend: `lib/stream.ts` (`consumeSSE`), `hooks/useAiAnalysis.ts` (insights, forecast analysis), `hooks/useAssistantChat.ts` (both chats). Use the hooks; they cancel, cache and translate

### Models and fallbacks
- `backend/llm/client.py`: `build_chat_model()` builds every chat model with `.with_fallbacks()`. `LLM_FALLBACK_MODELS` is a comma-separated list; empty turns fallbacks off
- Free models disappear from gateways without notice: when changing `DEFAULT_MODEL`, check the list the gateway publishes

### Assistants
- `ai/orchestrator/agent_factory.py`: up to `MAX_TOOL_ROUNDS` (3) tool rounds, then a last call with `tool_choice="none"` that has to answer
- Question and answer are saved together (`ConversationManager.save_exchange`); memories have one key per question, 200 per user and agent

### Knowledge base
- `knowledge/ingestion.py`: a document with a `source_id` replaces the earlier one of the same owner and type; unchanged text is skipped
- `knowledge/indexing.py`: shared documents (platform guide, stock profiles, forecasts, model quality). `knowledge/platform_guide.md` is what the support assistant knows about the UI: **update it, in both languages, when a page changes**
- `knowledge/hooks.py`: keeps it current after startup, data sync, stock changes, retraining, insights and reports. Insights and reports are private to their author. `KNOWLEDGE_INDEXING=false` turns it off (tests do)
- Pass `source_type=TOPICS[...]` from `knowledge/search.py` for "everything about inventory"
- The embedding model is multilingual because users ask in Arabic about English documents. Changing it needs a new `KNOWLEDGE_MATCH_THRESHOLD`; old vectors are ignored and rebuilt at the next start

### Key Files
- `backend/llm/cache.py` — Response cache
- `backend/llm/limits.py` — Token budgets & truncation
- `backend/llm/monitor.py` — LLM call monitoring
- `backend/llm/forecast_reasoning.py` — Forecast LLM reasoning (optimized)
- `backend/llm/executive_prompts.py` — Compressed system prompts
- `backend/agents/state.py` — Agent state with iteration counter
- `backend/agents/graph.py` — Agent graph with iteration limits
- `backend/agents/copilot_graph.py` — Copilot graph with iteration limits
- `backend/knowledge/rag.py` — Canonical RAG (with caching)
- `backend/knowledge/copilot.py` — Copilot with cleaned-up fallback
- `backend/llm/sse.py`, `errors.py`, `structured.py` — Streaming, error codes, JSON answers
- `backend/knowledge/indexing.py`, `hooks.py`, `platform_guide.md` — What the assistants know

