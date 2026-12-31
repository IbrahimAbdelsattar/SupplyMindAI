"""HTTP-level tests for authentication, authorization and tenant isolation."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from backend.auth.client_ip import get_client_ip
from backend.auth.passwords import hash_password
from backend.auth.rbac import is_at_least_role
from backend.auth.tokens import create_access_token
from backend.db import (
    AgentMemory,
    Base,
    KnowledgeDocument,
    KnowledgeEmbedding,
    SessionLocal,
    User,
    engine,
)
from backend.guardrails.config import GuardrailsConfig
from backend.guardrails.rate_limiter import RateLimiter
from backend.knowledge import search
from backend.main import app
from backend.routers import login as login_router
from backend.routers import notifications, system

PASSWORD = "original-password-1"
ROLES = ("admin", "manager", "analyst", "viewer")
REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def database():
    assert engine.url.database.endswith("test.db"), "tests must never touch the dev database"
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as db:
        for role in ROLES:
            db.add(User(
                id=role, name=role, email=f"{role}@supplymind.tech", role=role,
                password_hash=hash_password(PASSWORD), must_change_password=False,
                is_active=True, created_at=now, updated_at=now,
            ))
    login_router.rate_limiter._buckets.clear()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    # No `with`: lifespan would train/load models, which these tests do not need.
    return TestClient(app, raise_server_exceptions=False)


def login(client, email="viewer@supplymind.tech", password=PASSWORD, **kwargs):
    return client.post("/auth/login", json={"email": email, "password": password}, **kwargs)


def auth(user_id: str) -> dict[str, str]:
    with SessionLocal() as db:
        return {"Authorization": f"Bearer {create_access_token(db.get(User, user_id))}"}


def set_user(user_id: str, **values) -> None:
    with SessionLocal.begin() as db:
        for key, value in values.items():
            setattr(db.get(User, user_id), key, value)


# ── Sessions ─────────────────────────────────────────────────────────────────

def test_refresh_rotates_and_old_token_is_single_use(client):
    old = login(client).json()["refresh_token"]
    client.cookies.clear()

    first = client.post("/auth/refresh", json={"refresh_token": old})
    assert first.status_code == 200
    assert first.json()["refresh_token"] != old
    assert client.post("/auth/refresh", json={"refresh_token": old}).status_code == 401


def test_locked_account_reports_locked(client):
    set_user("viewer", locked_until=datetime.now(timezone.utc) + timedelta(minutes=5))
    assert login(client).status_code == 423


def test_lock_expires(client):
    set_user("viewer", locked_until=datetime.now(timezone.utc) - timedelta(minutes=5))
    assert login(client).status_code == 200


# ── Forced password change ───────────────────────────────────────────────────

def test_temporary_password_only_allows_changing_it(client):
    set_user("viewer", must_change_password=True)
    session = login(client).json()
    assert session["must_change_password"] is True
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    blocked = client.get("/api/v1/settings", headers=headers)
    assert (blocked.status_code, blocked.json()["detail"]) == (403, "Password change required")

    def change(new):
        return client.post("/auth/change-password", headers=headers,
                           json={"current_password": PASSWORD, "new_password": new})

    assert change(PASSWORD).status_code == 400
    assert change("a-brand-new-password").status_code == 200
    assert client.get("/api/v1/settings", headers=headers).status_code == 200


# ── RBAC ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("method,path,lowest_denied", [
    ("POST", "/api/v1/forecast/run", "manager"),
    ("POST", "/api/v1/mlops/train", "manager"),
    ("POST", "/api/v1/inventory/snapshot", "analyst"),
    ("POST", "/api/v1/reports/generate", "analyst"),
    ("POST", "/api/v1/data/sync", "analyst"),
    ("POST", "/api/v1/knowledge/ingest", "analyst"),
    ("POST", "/api/v1/knowledge/search", "viewer"),
    ("POST", "/api/v1/rag/query", "viewer"),
    ("POST", "/api/v1/copilot/chat", "viewer"),
    ("POST", "/api/v1/copilot/chat/stream", "viewer"),
    ("POST", "/api/v1/inventory/rag-query", "viewer"),
    ("POST", "/api/v1/forecast/insights", "viewer"),
    ("POST", "/api/v1/forecast/insights/stream", "viewer"),
    ("POST", "/api/v1/system/reports/generate", "analyst"),
    ("POST", "/api/v1/system/reports/generate/abc_analysis", "analyst"),
    ("DELETE", "/api/v1/system/reports/anything", "analyst"),
    ("GET", "/api/v1/system/reports/download/anything.csv", "viewer"),
    ("GET", "/api/v1/system/reports/list", "analyst"),
    ("GET", "/api/v1/mlops/metrics", "viewer"),
    ("GET", "/api/v1/mlops/langsmith", "viewer"),
    ("GET", "/api/v1/insights/monitor/stats", "viewer"),
    ("GET", "/api/v1/insights/monitor/recent", "viewer"),
    ("GET", "/api/v1/insights/monitor/cache", "viewer"),
])
def test_role_is_denied(client, method, path, lowest_denied):
    # A valid body for the knowledge routes, so 403 cannot be masked by a 422.
    body = {"title": "t", "content": "c", "query": "q", "question": "q", "message": "m"}
    kwargs = {} if method != "POST" else {"json": body}
    response = client.request(method, path, headers=auth(lowest_denied), **kwargs)
    assert response.status_code == 403
    assert "Insufficient permissions" in response.json()["detail"]


def test_permitted_role_still_gets_through(client):
    assert client.get("/api/v1/insights/monitor/stats", headers=auth("analyst")).status_code == 200
    assert client.get("/api/v1/system/reports/list", headers=auth("manager")).status_code == 200


def test_unknown_roles_are_denied():
    assert not is_at_least_role("ghost", "also-unknown")
    assert not is_at_least_role("admin", "also-unknown")
    assert is_at_least_role("admin", "manager")


# ── Reports ──────────────────────────────────────────────────────────────────

def test_report_paths_cannot_leave_the_directory(tmp_path, monkeypatch):
    reports, sibling = tmp_path / "reports", tmp_path / "reports-private"
    reports.mkdir()
    sibling.mkdir()
    (sibling / "secret.csv").write_text("x")
    monkeypatch.setattr(system, "REPORTS_DIR", reports)

    for name in ("../reports-private/secret.csv", "../x.csv", "/etc/passwd", ".."):
        with pytest.raises(system.HTTPException) as err:
            system._report_path(name)
        assert err.value.status_code == 403
    assert system._report_path("ok.csv") == reports / "ok.csv"


def test_report_delete_and_download(client, tmp_path, monkeypatch):
    monkeypatch.setattr(system, "REPORTS_DIR", tmp_path)
    (tmp_path / "abc_analysis_1.csv").write_text("a,b\n1,2\n")
    headers = auth("manager")
    assert client.get("/api/v1/system/reports/download/abc_analysis_1.csv", headers=headers).text == "a,b\n1,2\n"
    assert client.delete("/api/v1/system/reports/abc_analysis_1", headers=headers).status_code == 200
    assert not (tmp_path / "abc_analysis_1.csv").exists()


# ── Information leaks ────────────────────────────────────────────────────────

def test_validation_error_does_not_echo_submitted_values(client, caplog):
    response = client.post("/auth/login", json={"email": "not-an-email", "password": ["hunter2-secret"]})
    assert response.status_code == 422
    assert "hunter2-secret" not in response.text
    assert "hunter2-secret" not in caplog.text


@pytest.mark.parametrize("secret", ["supplymind-production-jwt-secret-key-32chars", ""])
def test_production_refuses_missing_or_published_jwt_secret(secret):
    env = {**os.environ, "ENVIRONMENT": "production", "JWT_SECRET_KEY": secret}
    result = subprocess.run([sys.executable, "-c", "import backend.auth.tokens"],
                            cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "JWT_SECRET_KEY" in result.stderr


# ── Rate limiting ────────────────────────────────────────────────────────────

def _request(peer: str, forwarded: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "client": (peer, 1), "headers": headers})


@pytest.mark.parametrize("peer,forwarded,expected", [
    ("8.8.8.8", "1.1.1.1", "8.8.8.8"),                       # direct client lying about itself
    ("172.18.0.5", "1.1.1.1", "1.1.1.1"),                    # one proxy
    ("172.18.0.5", "9.9.9.9, 1.1.1.1", "1.1.1.1"),           # client-supplied prefix ignored
    ("172.18.0.5", "9.9.9.9, 1.1.1.1, 172.18.0.2", "1.1.1.1"),  # Traefik + nginx
    ("172.18.0.5", None, "172.18.0.5"),
    ("172.18.0.5", "garbage", "172.18.0.5"),
])
def test_client_ip(peer, forwarded, expected):
    assert get_client_ip(_request(peer, forwarded)) == expected


def test_login_limit_is_per_ip_and_not_spoofable(client):
    def attempt(xff):
        return login(client, email="nobody@supplymind.tech", password="x",
                     headers={"X-Forwarded-For": xff}).status_code

    # Rotating the client-controlled prefix does not buy a fresh budget...
    statuses = [attempt(f"9.9.9.{i}, 1.1.1.1") for i in range(25)]
    assert statuses[0] == 401 and statuses[-1] == 429
    # ...and other people can still log in.
    assert login(client, headers={"X-Forwarded-For": "8.8.4.4"}).status_code == 200


def test_idle_buckets_are_released():
    limiter = RateLimiter()
    for i in range(50):
        limiter.check(ip=f"ip-{i}", endpoint="x")
    for bucket in limiter._buckets.values():
        bucket.last_refill -= limiter.MAX_IDLE_SECONDS + 1
    limiter._last_cleanup -= limiter.CLEANUP_INTERVAL_SECONDS + 1
    limiter.check(ip="fresh", endpoint="x")
    assert len(limiter._buckets) == 2


def test_throttled_response_keeps_cors_headers(client, monkeypatch):
    denied = RateLimiter(GuardrailsConfig(rate_limit_burst=0)).check(ip="1.1.1.1", endpoint="x")
    assert not denied.passed
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(RateLimiter, "check", lambda self, **_: denied)

    origin = "http://localhost:5173"
    response = client.get("/api/v1", headers={"Origin": origin})
    assert response.status_code == 429
    assert response.headers["access-control-allow-origin"] == origin


# ── Tenant isolation ─────────────────────────────────────────────────────────

@pytest.fixture
def private_knowledge(monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(search, "is_knowledge_available", lambda: True)
    monkeypatch.setattr(search, "embed_text", lambda _: [1.0, 0.0])
    with SessionLocal.begin() as db:
        for owner in ("viewer", "analyst", None):
            name = owner or "shared"
            db.add(KnowledgeDocument(id=name, user_id=owner, source_type="inventory", title=name,
                                     content=name, document_metadata={}, created_at=now, updated_at=now))
            db.add(AgentMemory(id=name, user_id=owner, agent_type="copilot", memory_key=name, content=name,
                               embedding=[1.0, 0.0], memory_metadata={}, created_at=now, updated_at=now))
        db.flush()
        for name in ("viewer", "analyst", "shared"):
            db.add(KnowledgeEmbedding(id=name, document_id=name, embedding=[1.0, 0.0], chunk_index=0,
                                      chunk_content=name, embedding_metadata={}, created_at=now))


@pytest.mark.parametrize("user_id,expected", [
    (None, {"shared"}), ("", {"shared"}), ("viewer", {"viewer", "shared"}),
])
def test_search_only_returns_own_and_shared(private_knowledge, user_id, expected):
    assert {h["title"] for h in search.semantic_search("q", user_id=user_id)} == expected
    assert {m["content"] for m in search.search_memory("q", user_id=user_id)} == expected


def test_tools_search_as_the_authenticated_user(private_knowledge):
    from backend.tools.knowledge_tools import recall_agent_memory_tool, search_inventory_knowledge

    config = {"configurable": {"user_id": "viewer"}}
    # The model may invent arguments; neither may widen what it can see.
    args = {"query": "q", "user_id": "analyst", "source_type": "conversation"}
    for tool in (search_inventory_knowledge, recall_agent_memory_tool):
        assert "config" not in tool.args and "user_id" not in tool.args
        as_user, anonymous = tool.invoke(args, config=config), tool.invoke(args)
        assert "viewer" in as_user and "shared" in as_user and "analyst" not in as_user
        assert "shared" in anonymous and "viewer" not in anonymous


def test_notification_state_is_per_user(client, tmp_path, monkeypatch):
    monkeypatch.setattr(notifications, "_notifications_file", tmp_path / "notifications.json")
    monkeypatch.setattr(notifications, "_USER_STATE_DIR", tmp_path / "state")
    monkeypatch.setattr(notifications, "_generate_notifications", lambda: [])
    notifications._save_notifications([
        {"id": str(i), "type": "stockout", "product_id": str(i), "created_at": "2026", "read": False}
        for i in range(3)
    ])
    one, two = auth("viewer"), auth("manager")
    base = "/api/v1/notifications"

    assert client.post(f"{base}/0/read", headers=one).status_code == 200
    assert client.delete(f"{base}/1", headers=one).status_code == 200
    assert client.delete(f"{base}/1", headers=one).status_code == 404
    assert client.get(f"{base}/unread-count", headers=one).json()["count"] == 1
    assert client.get(base, headers=one).json()["total"] == 2

    assert client.get(f"{base}/unread-count", headers=two).json()["count"] == 3
    assert client.post(f"{base}/read-all", headers=two).status_code == 200
    assert client.get(f"{base}/unread-count", headers=two).json()["count"] == 0
    assert client.get(f"{base}/unread-count", headers=one).json()["count"] == 1
