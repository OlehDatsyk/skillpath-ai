"""Test fixtures.

Tests run against a real PostgreSQL database (TEST_DATABASE_URL) and never reach the internet: OpenAI and Gemini
go through ``httpx.MockTransport`` fakes and the Anthropic client is a scripted fake; creating a real client
fails the test. All people, emails and projects here are fictional.
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://skillpath:skillpath@127.0.0.1:5469/skillpath_test"
)
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": TEST_DB,
        "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256-0123456789",
        "OPENAI_API_KEY": "",
        "ANTHROPIC_API_KEY": "",
        "GEMINI_API_KEY": "",
        "AI_PROVIDER": "auto",
        "FRONTEND_DIST": "",
        "FRONTEND_URL": "http://localhost:5173",
        "BACKEND_URL": "http://localhost:8000",
        "RENDER_EXTERNAL_URL": "",
        "DB_SCHEMA": "",
    }
)

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.ratelimit import limiter  # noqa: E402


def _ensure_database() -> None:
    url = make_url(TEST_DB)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}):
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    get_settings.cache_clear()
    _ensure_database()
    from alembic import command
    from alembic.config import Config

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(os.path.join(here, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "alembic"))
    cfg.attributes["skip_logging"] = True
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


def _no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"Unexpected outbound request in a test: {request.method} {request.url}")


def _forbidden_anthropic_client(*_a: Any) -> Any:
    raise AssertionError("A test tried to create a real Anthropic client. Use the fake_anthropic fixture.")


@pytest.fixture(autouse=True)
def clean_db(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    from app import models
    from app.ai import providers
    from app.catalog.seed import seed_catalog
    from app.db import get_engine, session_scope

    tables = ", ".join(t.name for t in models.Base.metadata.sorted_tables)
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    with session_scope() as session:
        seed_catalog(session)
    limiter.reset()
    get_settings.cache_clear()
    providers.set_http_transport(httpx.MockTransport(_no_network))
    monkeypatch.setattr(providers, "_sleep", lambda _s: None)
    monkeypatch.setattr(providers, "anthropic_client_factory", _forbidden_anthropic_client)
    yield
    providers.set_http_transport(None)
    get_settings.cache_clear()


@pytest.fixture
def settings_env(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    def apply(**values: str) -> None:
        for k, v in values.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()

    return apply


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


# --------------------------------------------------------------------------- AI fakes


class _Block:
    def __init__(self, text_value: str) -> None:
        self.type = "text"
        self.text = text_value


class _Message:
    def __init__(self, text_value: str, stop_reason: str = "end_turn") -> None:
        self.content = [_Block(text_value)]
        self.stop_reason = stop_reason


class FakeAnthropic:
    """Scripted stand-in for ``anthropic.Anthropic``. Items: dicts (returned as JSON), (text, stop_reason) tuples,
    exceptions, or callables taking the request kwargs. The last item repeats."""

    def __init__(self) -> None:
        self.script: list[Any] = [{}]
        self.calls: list[dict[str, Any]] = []
        outer = self

        class _Messages:
            def create(self, **kwargs: Any) -> _Message:
                return outer._create(kwargs)

        class _Beta:
            messages = _Messages()

        self.messages = _Messages()
        self.beta = _Beta()

    def set(self, *items: Any) -> None:
        self.script = list(items)

    def factory(self, api_key: str, timeout: float, max_retries: int) -> FakeAnthropic:
        return self

    def _create(self, kwargs: dict[str, Any]) -> _Message:
        self.calls.append(kwargs)
        item = self.script[min(len(self.calls) - 1, len(self.script) - 1)]
        if callable(item) and not isinstance(item, type):
            item = item(kwargs)
        if isinstance(item, BaseException):
            raise item
        if isinstance(item, tuple):
            return _Message(item[0], item[1])
        if isinstance(item, dict):
            return _Message(json.dumps(item))
        return _Message(str(item))

    def user_prompt(self, i: int = -1) -> str:
        return str(self.calls[i]["messages"][0]["content"])

    def system_prompt(self, i: int = -1) -> str:
        return str(self.calls[i]["system"])


@pytest.fixture
def fake_anthropic(monkeypatch: pytest.MonkeyPatch, settings_env: Callable[..., None]) -> FakeAnthropic:
    from app.ai import providers

    fake = FakeAnthropic()
    monkeypatch.setattr(providers, "anthropic_client_factory", fake.factory)
    settings_env(ANTHROPIC_API_KEY="test-dummy-anthropic-key", AI_PROVIDER="anthropic")
    return fake


class HttpRecorder:
    def __init__(self) -> None:
        self.responses: list[Any] = []
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses[min(len(self.requests) - 1, len(self.responses) - 1)]
        if isinstance(item, BaseException):
            raise item
        status, body = item
        return (
            httpx.Response(status, text=body) if isinstance(body, str) else httpx.Response(status, json=body)
        )


@pytest.fixture
def http_ai() -> HttpRecorder:
    from app.ai import providers

    rec = HttpRecorder()
    providers.set_http_transport(httpx.MockTransport(rec))
    return rec


# --------------------------------------------------------------------------- accounts and helpers


STRONG_PASSWORD = "Correct-Horse-42"


class Account:
    def __init__(self, client: TestClient, email: str, token: str, user_id: str) -> None:
        self.client = client
        self.email = email
        self.token = token
        self.user_id = user_id

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, path: str, **kw: Any) -> Any:
        return self.client.get(path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def post(self, path: str, **kw: Any) -> Any:
        return self.client.post(path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def put(self, path: str, **kw: Any) -> Any:
        return self.client.put(path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def patch(self, path: str, **kw: Any) -> Any:
        return self.client.patch(path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def delete(self, path: str, **kw: Any) -> Any:
        return self.client.request("DELETE", path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def ok(self, method: str, path: str, expect: int = 200, **kw: Any) -> Any:
        r = getattr(self, method)(path, **kw)
        assert r.status_code == expect, f"{method.upper()} {path}: {r.status_code} {r.text}"
        return (
            r.json() if r.content and r.headers.get("content-type", "").startswith("application/json") else r
        )

    # --- catalogue helpers
    def skill_id(self, slug: str) -> str:
        skills = self.ok("get", "/api/catalog/skills")
        return next(s["id"] for s in skills if s["slug"] == slug)

    def role_id(self, slug: str) -> str:
        roles = self.ok("get", "/api/catalog/roles")
        return next(r["id"] for r in roles if r["slug"] == slug)

    def set_skill(self, slug: str, level: int, confidence: int = 3) -> dict[str, Any]:
        return dict(
            self.ok(
                "post",
                "/api/me/skills",
                201,
                json={"skill_id": self.skill_id(slug), "level": level, "confidence": confidence},
            )
        )

    def onboard(
        self,
        role_slug: str = "backend-developer",
        weekly_hours: float = 6,
        target_weeks: int = 12,
        **extra: Any,
    ) -> dict[str, Any]:
        body = {
            "experience_level": "some",
            "experience_summary": "Fictional learner: two years of spreadsheet work.",
            "interests": ["backend", "data"],
            "career_goal": "Move into backend development.",
            "target_role_id": self.role_id(role_slug),
            "weekly_hours": weekly_hours,
            "study_days": ["mon", "wed", "sat"],
            "preferred_formats": ["hands_on", "reading"],
            "target_weeks": target_weeks,
            "explanation_level": "beginner",
            **extra,
        }
        return dict(self.ok("post", "/api/profile/onboarding", json=body))

    def roadmap(self, **body: Any) -> dict[str, Any]:
        return dict(self.ok("post", "/api/roadmaps", 201, json=body))


@pytest.fixture
def make_account(client: TestClient) -> Callable[..., Account]:
    def factory(email: str | None = None, password: str = STRONG_PASSWORD) -> Account:
        email = email or f"learner-{uuid.uuid4().hex[:8]}@example.com"
        response = client.post(
            "/api/auth/register", json={"email": email, "password": password, "full_name": "Test Learner"}
        )
        assert response.status_code == 201, response.text
        data = response.json()
        return Account(client, email, data["access_token"], data["user"]["id"])

    return factory


@pytest.fixture
def account(make_account: Callable[..., Account]) -> Account:
    return make_account()


def all_tasks(roadmap: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for p in roadmap["phases"] for t in p["tasks"]]
