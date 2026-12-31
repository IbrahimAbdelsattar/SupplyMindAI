"""Knowledge base, assistants, streaming and AI analyses, with a scripted model and embeddings."""

from __future__ import annotations

import asyncio
import json
import re
import time
import zlib
from dataclasses import replace
from datetime import datetime, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.tools import tool
from sqlalchemy import select

from backend.ai.orchestrator.agent_factory import MAX_TOOL_ROUNDS, AgentFactory, BaseAgent, NoAnswer
from backend.ai.orchestrator.model_registry import ModelRegistry
from backend.ai.orchestrator.response_validator import StreamGate
from backend.auth.tokens import create_access_token
from backend.db import Base, Conversation, KnowledgeDocument, KnowledgeEmbedding, SessionLocal, User, engine
from backend.globals import STORE
from backend.knowledge import hooks, indexing, ingestion, memory, rag, search
from backend.knowledge.config import get_knowledge_settings
from backend.knowledge.ingestion import ingest_document
from backend.llm import client as llm_client
from backend.llm import sse
from backend.llm.structured import parse_json_object
from backend.main import app
from backend.routers import quick_actions
from backend.services import analysis_service, forecast_intelligence, forecast_reasoning_service, insight_service

WORDS = re.compile(r"\w+")


def fake_embedding(text: str) -> list[float]:
    """Texts that share words point the same way."""
    vector = [0.0] * 256
    for word in WORDS.findall(text.lower()):
        vector[zlib.crc32(word.encode()) % 256] = 1.0
    return vector


class FakeModel:
    """Plays back replies: a string, a list of tool calls, or an exception."""

    model_name = "fake"

    def __init__(self, *replies):
        self.replies, self.prompts, self.bindings = list(replies), [], []

    def bind_tools(self, tools, **kwargs):
        self.bindings.append(kwargs)
        return self

    def _next(self, messages):
        self.prompts.append(messages)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    def invoke(self, messages, *_, **__):
        reply = self._next(messages)
        return AIMessage(content=reply) if isinstance(reply, str) else AIMessage(content="", tool_calls=reply)

    async def astream(self, messages, *_, **__):
        reply = self._next(messages)
        if isinstance(reply, str):
            for piece in re.findall(r"\S+\s*|\s+", reply):
                yield AIMessageChunk(content=piece)
        else:
            yield AIMessageChunk(content="", tool_call_chunks=[
                {"name": c["name"], "args": json.dumps(c["args"]), "id": c["id"], "index": i}
                for i, c in enumerate(reply)
            ])


@pytest.fixture(autouse=True)
def database(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    for module in (search, memory):
        monkeypatch.setattr(module, "embed_text", fake_embedding)
    monkeypatch.setattr(ingestion, "embed_texts_batch", lambda texts: [fake_embedding(t) for t in texts])
    AgentFactory._instances.clear()
    yield
    AgentFactory._instances.clear()
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as db:
        user = User(
            id="u1", name="U", email="u1@supplymind.tech", role="admin", password_hash="-",
            must_change_password=False, is_active=True, created_at=now, updated_at=now,
        )
        db.add(user)
        db.flush()
        token = create_access_token(user)
    # No `with`: lifespan would train/load models, which these tests do not need.
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def indexing_on(monkeypatch):
    settings = replace(get_knowledge_settings(), indexing_enabled=True, ingestion_async=False)
    for module in (hooks, quick_actions):
        monkeypatch.setattr(module, "get_knowledge_settings", lambda: settings)


def use_model(monkeypatch, model):
    monkeypatch.setattr(ModelRegistry, "get_model", classmethod(lambda cls, _: model))
    return model


def call(name="echo", call_id="c1", **args):
    return {"name": name, "args": args, "id": call_id}


@tool
def echo(text: str) -> str:
    """Repeat the text."""
    return f"echo: {text}"


def make_agent(monkeypatch, model, tools=(echo,), agent_type="inventory"):
    use_model(monkeypatch, model)
    agent = BaseAgent(agent_type)
    agent.tools = list(tools)
    AgentFactory._instances[agent_type] = agent
    return agent


def events_of(response) -> list[tuple[str, dict]]:
    found = []
    for block in response.text.split("\n\n"):
        if block.startswith("event: "):
            head, data = block.split("\n", 1)
            found.append((head.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return found


# ── Knowledge base ───────────────────────────────────────────────────────────

def store(content, user_id=None, source_id="P1", source_type="inventory", title="Pump"):
    return ingest_document(title=title, content=content, source_type=source_type, source_id=source_id, user_id=user_id)


def test_a_newer_version_replaces_the_older_one():
    store("stock 5 units")
    assert store("stock 5 units")["unchanged"]
    assert not store("stock 90 units")["unchanged"]
    with SessionLocal() as db:
        assert [d.content for d in db.scalars(select(KnowledgeDocument))] == ["stock 90 units"]
        assert len(db.scalars(select(KnowledgeEmbedding)).all()) == 1


def test_versions_of_different_owners_do_not_replace_each_other():
    store("shared stock")
    store("mine stock", user_id="u1")
    store("theirs stock", user_id="u2")
    found = {hit["content"] for hit in search.semantic_search("stock", user_id="u1")}
    assert found == {"shared stock", "mine stock"}


def test_search_returns_the_passage_that_matched():
    filler = "\n".join(f"paragraph {i} about nothing in particular" for i in range(120))
    store(f"{filler}\nthe reactor valve needs grease\n{filler}")
    content = search.semantic_search("reactor valve grease")[0]["content"]
    assert "reactor valve" in content and len(content) <= 1500


def test_search_accepts_a_family_of_types():
    for kind in ("inventory", "incident", "forecast"):
        store(f"pump {kind}", source_type=kind, title=kind)
    hits = search.semantic_search("pump", source_type=search.TOPICS["inventory"])
    assert {hit["source_type"] for hit in hits} == {"inventory", "incident"}


def test_a_named_product_is_found_however_the_question_is_worded():
    indexing.index_inventory()
    [hit] = search.semantic_search("zzz", product_id="MX_IND") or [None]
    assert hit is None  # nothing in common at all
    [hit] = search.semantic_search("what is the status here", product_id="MX_IND")
    assert hit["source_id"] == "MX_IND"


def test_vectors_of_another_model_are_ignored():
    store("pump stock")
    with SessionLocal.begin() as db:
        db.scalars(select(KnowledgeEmbedding)).one().embedding_metadata = {"model": "another"}
    assert search.semantic_search("pump stock") == []


def test_removed_products_leave_the_index():
    def document(source_id):
        return {"title": source_id, "content": source_id, "source_type": "inventory", "source_id": source_id}

    store("uploaded by a person", source_id="manual")
    indexing._index([document("A"), document("B")], kind="inventory", complete=True)
    counts = indexing._index([document("A")], kind="inventory", complete=True)
    assert counts == {"indexed": 0, "unchanged": 1, "failed": 0}
    with SessionLocal() as db:
        assert set(db.scalars(select(KnowledgeDocument.source_id))) == {"A", "manual"}


def test_index_covers_guide_and_every_product():
    counts = indexing.index_platform_and_inventory()
    assert counts["failed"] == 0
    with SessionLocal() as db:
        documents = db.scalars(select(KnowledgeDocument)).all()
    assert {d.source_id for d in documents if d.source_type == "inventory"} == set(STORE.products()["product_id"])
    languages = {(d.document_metadata or {}).get("language") for d in documents if d.source_type == "general"}
    assert languages == {"en", "ar"}
    assert indexing.index_platform_and_inventory()["indexed"] == 0


def test_hooks_do_nothing_when_switched_off(monkeypatch):
    monkeypatch.setattr(hooks, "_executor", None)  # using it would raise
    hooks.on_stock_changed("MX_IND")


def test_insights_and_reports_are_stored_for_their_owner_only(indexing_on):
    hooks.on_insight_generated(product_id="P1", user_id="u1", result={"executive_summary": "pump risk", "insights": []})
    hooks.on_report_generated(report_id="abc", title="ABC", table=pd.DataFrame({"pump": [1]}), user_id="u1")
    assert len(search.semantic_search("pump", user_id="u1")) == 2
    assert search.semantic_search("pump", user_id="u2") == []


# ── Answers from the knowledge base ──────────────────────────────────────────

def test_rag_answer_uses_live_stock_and_names_its_sources(monkeypatch):
    store("pump stock profile")
    model = FakeModel("Order more.")
    monkeypatch.setattr(rag, "get_llm", lambda **_: model)
    result = rag.rag_query("pump stock for test", source_type="inventory")
    assert result["answer"] == "Order more." and result["grounded"]
    assert [source["title"] for source in result["sources"]] == ["Pump"]
    assert "content" not in result["sources"][0]
    prompt = model.prompts[0][1].content
    assert "pump stock profile" in prompt and "Stock position per product" in prompt


@pytest.mark.parametrize("model,code", [(FakeModel(RuntimeError("secret-key-123")), "failed"), (None, "unavailable")])
def test_rag_failure_is_reported_without_details(monkeypatch, model, code):
    store("pump stock")
    monkeypatch.setattr(rag, "get_llm", lambda **_: model)
    result = rag.rag_query(f"pump {code}")
    assert result["error"] == code and not result["grounded"] and "secret" not in result["answer"]


def test_snapshot_puts_products_to_order_first():
    lines = rag.get_operational_snapshot().splitlines()[1:]
    assert len(lines) == len(STORE.products())
    needs_order = ["order" in line and "no order" not in line for line in lines]
    assert needs_order == sorted(needs_order, reverse=True) and any(needs_order)


# ── Assistants ───────────────────────────────────────────────────────────────

def test_both_sides_of_a_conversation_are_remembered(monkeypatch):
    model = FakeModel("Ten units.", "As I said, ten.")
    agent = make_agent(monkeypatch, model)
    agent.execute("How many pumps?", "u1", "s1")
    agent.execute("Are you sure?", "u1", "s1")
    assert [m.content for m in model.prompts[1][1:]] == ["How many pumps?", "Ten units.", "Are you sure?"]
    with SessionLocal() as db:
        roles = [c.role for c in db.scalars(select(Conversation).order_by(Conversation.created_at))]
    assert roles == ["user", "assistant"] * 2


def test_conversations_of_others_stay_out(monkeypatch):
    model = FakeModel("Ten units.")
    agent = make_agent(monkeypatch, model)
    agent.execute("How many pumps?", "u1", "s1")
    agent.execute("How many pumps?", "u2", "s1")
    assert len(model.prompts[1]) == 2
    assert "Ten units" not in model.prompts[1][0].content


def test_memories_add_up_instead_of_overwriting(monkeypatch):
    agent = make_agent(monkeypatch, FakeModel("Answer."))
    for question in ("pump stock", "valve stock", "pump stock"):
        agent.execute(question, "u1", "s1")
    assert len(memory.recall_memory("stock", agent_type="inventory", user_id="u1")) == 2


@pytest.mark.parametrize("streamed", [False, True])
def test_a_model_that_keeps_calling_tools_still_answers(monkeypatch, streamed):
    replies = [[call(text=str(i), call_id=f"c{i}")] for i in range(MAX_TOOL_ROUNDS)] + ["Final answer."]
    model = FakeModel(*replies)
    agent = make_agent(monkeypatch, model)
    if streamed:
        async def collect():
            return [event async for event in agent.astream_execute("q", "u1", "s1")]

        events = asyncio.run(collect())
        assert [e["code"] for e in events if e["type"] == "status"] == ["tools"] * MAX_TOOL_ROUNDS
        answer = events[-1]["answer"]
        assert "".join(e["text"] for e in events if e["type"] == "token") == answer
    else:
        answer = agent.execute("q", "u1", "s1")["answer"]
    assert answer == "Final answer."
    assert model.bindings[-1] == {"tool_choice": "none"}
    assert "echo: 0" in [m.content for m in model.prompts[-1]]


def test_an_empty_reply_is_an_error_and_is_not_saved(monkeypatch):
    agent = make_agent(monkeypatch, FakeModel(""))
    with pytest.raises(NoAnswer):
        agent.execute("q", "u1", "s1")
    with SessionLocal() as db:
        assert db.scalars(select(Conversation)).all() == []


def test_a_tool_error_does_not_reach_the_model(monkeypatch):
    @tool
    def broken(text: str) -> str:
        """Fail."""
        raise ValueError("password=hunter2")

    model = FakeModel([call("broken", text="x")], "Could not look it up.")
    make_agent(monkeypatch, model, tools=(broken,)).execute("q", "u1", "s1")
    assert model.prompts[-1][-1].content == "Tool failed: ValueError"


def test_other_requests_are_served_while_an_answer_is_prepared(monkeypatch):
    @tool
    def slow(text: str) -> str:
        """Take a while."""
        time.sleep(0.3)
        return "done"

    agent = make_agent(monkeypatch, FakeModel([call("slow", text="x")], "Done."), tools=(slow,))

    async def run():
        longest, last = 0.0, time.monotonic()
        answer = asyncio.create_task(_drain(agent.astream_execute("q", "u1", "s1")))
        while not answer.done():
            await asyncio.sleep(0.01)
            now = time.monotonic()
            longest, last = max(longest, now - last), now
        await answer
        return longest

    assert asyncio.run(run()) < 0.2


async def _drain(events):
    return [event async for event in events]


# ── Streaming ────────────────────────────────────────────────────────────────

def test_chat_stream(client, monkeypatch):
    make_agent(monkeypatch, FakeModel([call(text="x")], "Ten units left."))
    response = client.post("/api/v1/copilot/chat/stream", json={"message": "stock?", "mode": "business"})
    assert response.headers["x-accel-buffering"] == "no"
    events = events_of(response)
    assert events[0] == ("status", {"code": "tools", "message": "Looking up your data..."})
    assert "".join(data["text"] for kind, data in events if kind == "token") == "Ten units left."
    result = next(data for kind, data in events if kind == "result")
    assert result["answer"] == "Ten units left." and result["session_id"]
    assert events[-1][0] == "done"


def test_chat_words_leave_the_server_one_by_one(client, monkeypatch):
    """The middleware used to collect the whole answer before sending any of it."""
    make_agent(monkeypatch, FakeModel("one two three four five"))
    body = json.dumps({"message": "stock?", "mode": "business"}).encode()
    parts = []

    async def receive():
        if not parts and not getattr(receive, "read", False):
            receive.read = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.sleep(60)

    async def send(message):
        if message.get("body"):
            parts.append(message["body"].decode())

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": "/api/v1/copilot/chat/stream", "raw_path": b"/api/v1/copilot/chat/stream", "query_string": b"",
        "headers": [(k.lower().encode(), v.encode()) for k, v in {
            **client.headers, "host": "testserver", "content-type": "application/json", "content-length": str(len(body)),
        }.items()],
        "client": ("127.0.0.1", 1), "server": ("testserver", 80), "root_path": "",
    }
    asyncio.run(asyncio.wait_for(app(scope, receive, send), 10))
    assert len([part for part in parts if part.startswith("event: token")]) == 5


def test_secrets_are_not_streamed():
    def stream(text):
        gate = StreamGate()
        return "".join(gate.push(text[i:i + 3]) for i in range(0, len(text), 3))

    leaked = stream("Here it is. api_key: sk-abcdefghijklmnopqrstuvwxyz and more")
    assert leaked.startswith("Here it is. ") and "sk-" not in leaked and "more" not in leaked
    harmless = "Sales in 2023 2024 rose. A token: small. Done."
    assert stream(harmless) == harmless


@pytest.mark.parametrize("model,code", [(FakeModel(RuntimeError("secret-key-123")), "failed"), (None, "unavailable")])
def test_chat_stream_failure(client, monkeypatch, model, code):
    make_agent(monkeypatch, model)
    response = client.post("/api/v1/copilot/chat/stream", json={"message": "stock?", "mode": "business"})
    kinds = events_of(response)
    assert [kind for kind, _ in kinds] == ["error", "done"] and kinds[0][1]["code"] == code
    assert "secret" not in response.text


def test_a_silent_stream_is_kept_open_and_stopped_with_its_reader(monkeypatch):
    monkeypatch.setattr(sse, "KEEPALIVE_SECONDS", 0.02)
    stopped = []

    async def events():
        try:
            await asyncio.sleep(0.05)
            yield {"type": "token", "text": "a"}
            await asyncio.sleep(60)
        finally:
            stopped.append(True)

    async def run():
        stream = sse._as_sse(events())
        seen = []
        async for part in stream:
            seen.append(part)
            if part.startswith("event: token"):
                break
        await stream.aclose()
        await asyncio.sleep(0.01)
        return seen

    seen = asyncio.run(run())
    assert seen[0].startswith(": ") and seen[-1].startswith("event: token") and stopped == [True]


def test_fallback_models(monkeypatch):
    monkeypatch.delenv("LLM_FALLBACK_MODELS", raising=False)
    assert llm_client.fallback_models("m", "https://api.openai.com/v1") == []
    assert llm_client.fallback_models(llm_client.DEFAULT_MODEL, "https://openrouter.ai/api/v1") == llm_client.FALLBACK_MODELS
    monkeypatch.setenv("LLM_FALLBACK_MODELS", "a, m ,b")
    model = llm_client.build_chat_model(
        model="m", api_key="k", base_url="https://api.openai.com/v1", temperature=0, max_tokens=5, timeout=1
    )
    assert [m.model_name for m in model.fallbacks] == ["a", "b"]
    assert model.model_name == "m"
    assert [m.bound.model_name for m in model.bind_tools([echo]).fallbacks] == ["a", "b"]


# ── Analyses ─────────────────────────────────────────────────────────────────

INSIGHTS = {
    "executive_summary": "Stock is short.",
    "insights": [
        {"title": "Low stock", "description": "Runs out.", "evidence": "4 days", "impact": "HIGH", "direction": "sideways"},
        {"title": "no description"},
    ],
    "recommendations": ["Order 100"],
}


def test_parse_json_object():
    assert parse_json_object('Sure:\n```json\n{"a": "x}"}\n```\nBye') == {"a": "x}"}
    with pytest.raises(ValueError):
        parse_json_object("no json")


@pytest.mark.parametrize("path", ["/api/v1/insights/generate", "/api/v1/forecast/insights"])
def test_insights(client, monkeypatch, path):
    model = use_model(monkeypatch, FakeModel(f"```json\n{json.dumps(INSIGHTS)}\n```"))
    body = client.post(path, json={"product_id": "MX_IND", "language": "ar"}).json()
    result = body.get("insights") if path.endswith("forecast/insights") else body
    assert result["executive_summary"] == "Stock is short."
    [insight] = result["insights"]
    assert (insight["impact"], insight["direction"], insight["evidence"]) == ("high", "flat", "4 days")
    assert "Arabic" in model.prompts[0][0].content


def test_insights_stream_and_failures(client, monkeypatch):
    use_model(monkeypatch, FakeModel(json.dumps(INSIGHTS)))
    events = events_of(client.post("/api/v1/insights/generate/stream", json={"product_id": "MX_IND"}))
    assert [data["code"] for kind, data in events if kind == "status"] == ["reading", "writing"]
    assert events[-2][0] == "result" and events[-2][1]["recommendations"] == ["Order 100"]

    use_model(monkeypatch, FakeModel("I cannot do that"))
    events = events_of(client.post("/api/v1/insights/generate/stream", json={"product_id": "MX_IND"}))
    assert events[-2] == ("error", {"code": "failed", "message": "The AI could not answer this time. Please try again."})
    assert client.post("/api/v1/insights/generate", json={"product_id": "MX_IND"}).status_code == 502
    use_model(monkeypatch, None)
    assert client.post("/api/v1/insights/generate", json={"product_id": "MX_IND"}).status_code == 503
    assert client.post("/api/v1/insights/generate", json={"product_id": "NOPE"}).status_code == 404


def test_insight_context_matches_the_reorder_plan():
    from backend.analytics import reorder_plan

    text = insight_service._build_messages("MX_IND", "en")[0].content
    plan = reorder_plan(STORE, "MX_IND")
    assert f"Reorder point: {plan.reorder_point:,}" in text and "EGP" in text and "$" not in text


def test_forecast_reasoning_looks_the_figures_up_itself(client, monkeypatch):
    from backend.schemas.forecast import MonthlyPrediction

    monkeypatch.setattr(forecast_reasoning_service, "monthly_predictions", lambda _, months: [
        MonthlyPrediction(period=f"2027-0{i + 1}", predicted_demand=1234, demand_low=1000, demand_high=1500, confidence_level=81.5)
        for i in range(months)
    ])
    model = use_model(monkeypatch, FakeModel(json.dumps({"summary": "Fine.", "risks": [{"title": "R"}, "bad"]})))
    events = events_of(client.post("/api/v1/forecast/reasoning/stream", json={"product_id": "MX_IND", "horizon_days": 90}))
    assert events[-2] == ("result", {
        "summary": "Fine.", "risks": [{"title": "R"}], "recommendations": [], "revenue_opportunities": [],
    })
    prompt = model.prompts[0][0].content
    for expected in ("2027-03: 1,234 units (likely 1,000 to 1,500)", "sold", "Lead time", "81.5%", "Last 12 months"):
        assert expected in prompt
    assert client.post("/api/v1/forecast/reasoning/stream", json={"product_id": "EX_POLY"}).status_code == 404


# ── Endpoints that used to fail or return nothing ────────────────────────────

def test_inventory_snapshot_works_without_embeddings(client, indexing_on, monkeypatch):
    body = client.post("/api/v1/inventory/snapshot").json()
    assert body["products"] == len(STORE.products()) and body["knowledge"]["failed"] == 0

    def unavailable(_):
        raise RuntimeError("model not downloaded")

    monkeypatch.setattr(ingestion, "embed_texts_batch", unavailable)
    with SessionLocal.begin() as db:
        for document in db.scalars(select(KnowledgeDocument)):
            document.document_metadata = {}
    response = client.post("/api/v1/inventory/snapshot")
    assert response.status_code == 200 and "could not be updated" in response.json()["message"]


class SmallStore:
    def __init__(self, sales, products):
        self._sales, self._products = pd.DataFrame(sales), pd.DataFrame({"product_id": products})

    def sales_daily(self):
        return self._sales

    def products(self):
        return self._products


def test_abc_tiers(monkeypatch):
    sales = {"product_id": ["a", "b", "c"], "date": ["2024-01-01"] * 3, "qty": [1, 1, 1], "revenue": [900, 60, 40]}
    monkeypatch.setattr(analysis_service, "STORE", SmallStore(sales, ["a", "b", "c", "unsold"]))
    rows = {row["product_id"]: row for row in analysis_service.abc_analysis()}
    assert [rows[p]["tier"] for p in ("a", "b", "c", "unsold")] == ["A", "B", "C", "C"]
    assert rows["c"]["cumulative_pct"] == 100


def test_xyz_ignores_the_running_month(monkeypatch):
    months = pd.period_range("2023-01", "2023-12", freq="M")
    rows = [("steady", f"{m}-15", 100) for m in months] + [("erratic", "2023-06-15", 100)]
    rows += [("steady", "2024-01-03", 1)]
    sales = pd.DataFrame(rows, columns=["product_id", "date", "qty"])
    monkeypatch.setattr(analysis_service, "STORE", SmallStore(sales, ["steady", "erratic", "unsold"]))
    found = {row["product_id"]: row for row in analysis_service.xyz_analysis()}
    assert found["steady"]["tier"] == "X" and found["steady"]["variation"] == 0
    assert found["erratic"]["tier"] == "Z" and found["unsold"]["tier"] is None


@pytest.fixture
def two_years(monkeypatch):
    days = pd.date_range("2022-01-01", "2023-12-31")
    qty = [20 if day.year == 2023 else 10 for day in days]
    qty[-60] = 400
    monkeypatch.setattr(forecast_intelligence, "STORE", SmallStore({"product_id": "p", "date": days, "qty": qty}, ["p"]))


def test_trend_compares_whole_years(two_years, monkeypatch):
    analysis = forecast_intelligence.analyze_product("p")
    assert analysis["trend"] == "increasing" and analysis["data_through"] == "2023-12"
    assert analysis["change_vs_year_before_pct"] > 90
    assert analysis["seasonality"]["years"] == 2


def test_anomalies_find_the_unusual_week(two_years):
    anomalies = forecast_intelligence.detect_anomalies("p")
    # The step at new year is a change of level; only the single spike is an anomaly.
    assert [(a["direction"], a["units"]) for a in anomalies if a["week_start"] > "2023-02"] == [("high", 520)]


def test_intelligence_endpoints(client):
    for name in ("analyze", "anomalies"):
        assert client.get(f"/api/v1/forecast/intelligence/{name}", params={"product_id": "MX_IND"}).status_code == 200
        assert client.get(f"/api/v1/forecast/intelligence/{name}", params={"product_id": "NOPE"}).status_code == 404
    for name in ("abc", "xyz"):
        assert len(client.get(f"/api/v1/inventory/{name}-analysis").json()[f"{name}_analysis"]) == len(STORE.products())
