"""Portfolio management, uploads, analytics, and privacy: isolation (IDOR), export, deletion, logs, headers."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import session_scope
from app.main import RedactingFilter
from app.models import AuditEvent, Project, RoadmapTask, StudySession, User, UserSkill
from app.routers.progress import streaks
from tests.conftest import STRONG_PASSWORD, Account, all_tasks

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def upload(account: Account, project_id: str, name: str, data: bytes) -> Any:
    return account.post(
        f"/api/projects/{project_id}/files",
        content=data,
        headers={**account.headers, "Content-Type": "application/octet-stream", "X-Filename": quote(name)},
    )


def make_project(account: Account, **kw: Any) -> dict[str, Any]:
    body = {"title": "Library API", "description": "A REST API", "status": "in_progress", **kw}
    return dict(account.ok("post", "/api/projects", 201, json=body))


# --------------------------------------------------------------------------- portfolio


def test_project_crud_and_github_links(account: Account) -> None:
    project = make_project(
        account,
        repo_url="https://github.com/example-user/library-api.git",
        skill_ids=[account.skill_id("python"), account.skill_id("python")],
    )
    assert project["repo_url"] == "https://github.com/example-user/library-api"
    assert project["repo_verified"] is False and project["skills"] == ["Python"]
    for bad in (
        "https://gitlab.com/a/b",
        "https://github.com/onlyowner",
        "http://github.com/a/b",
        "https://github.com/a/b/tree/main",
    ):
        assert account.post("/api/projects", json={"title": "x", "repo_url": bad}).status_code == 422, bad
    done = account.ok(
        "put", f"/api/projects/{project['id']}", json={"title": "Library API v2", "status": "completed"}
    )
    assert done["completed_on"] == date.today().isoformat()
    assert (
        account.put(
            f"/api/projects/{project['id']}",
            json={
                "title": "x",
                "status": "completed",
                "started_on": "2026-12-10",
                "completed_on": "2026-12-01",
            },
        ).status_code
        == 422
    )
    account.ok("delete", f"/api/projects/{project['id']}", 204)
    assert account.ok("get", "/api/projects") == []


def test_safe_uploads(account: Account, settings_env: Callable[..., None]) -> None:
    project = make_project(account)
    ok = upload(account, project["id"], "screenshot.png", PNG)
    assert ok.status_code == 201 and ok.json()["content_type"] == "image/png"
    notes = upload(account, project["id"], "notes.md", b"# What I learned\n- joins")
    assert notes.status_code == 201
    for name, data, reason in (
        ("page.html", b"<html><script>alert(1)</script></html>", "Only PNG"),
        ("evil.svg", b"<svg onload=alert(1)>", "Only PNG"),
        ("fake.png", b"<!doctype html><script>", "not an allowed type"),
        ("fake.pdf", PNG, "does not match"),
        ("notes.txt", b"\x00\x01binary", "not an allowed type"),
        ("noext", b"hello", "extension"),
        ("empty.txt", b"", "empty"),
    ):
        r = upload(account, project["id"], name, data)
        assert r.status_code == 415 and reason in r.json()["detail"], (name, r.text)
    settings_env(MAX_UPLOAD_BYTES="2048")
    assert upload(account, project["id"], "big.txt", b"a" * 4096).status_code == 413
    file_id = ok.json()["id"]
    download = account.get(f"/api/projects/{project['id']}/files/{file_id}")
    assert download.status_code == 200 and download.content == PNG
    assert download.headers["content-disposition"].startswith("attachment;")
    assert download.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in download.headers["content-security-policy"]
    traversal = upload(account, project["id"], "../../etc/passwd.txt", b"hello")
    assert traversal.status_code == 201 and traversal.json()["filename"] == "passwd.txt"
    account.ok("delete", f"/api/projects/{project['id']}/files/{file_id}", 204)


def test_upload_quota(account: Account, settings_env: Callable[..., None]) -> None:
    settings_env(MAX_FILES_PER_USER="1")
    project = make_project(account)
    assert upload(account, project["id"], "a.txt", b"one").status_code == 201
    assert upload(account, project["id"], "b.txt", b"two").status_code == 409


# --------------------------------------------------------------------------- analytics


def test_analytics_use_actual_activity(account: Account) -> None:
    empty = account.ok("get", "/api/analytics")
    assert empty["totals"]["study_minutes_all_time"] == 0 and empty["consistency"]["current_streak_days"] == 0
    assert empty["quiz_scores"] == [] and empty["roadmaps"] == []
    account.onboard(weekly_hours=1)
    rm = account.roadmap()
    task = all_tasks(rm)[0]
    account.ok(
        "post",
        f"/api/roadmaps/{rm['id']}/tasks/{task['id']}/status",
        json={"status": "done", "actual_minutes": 40},
    )
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    account.ok(
        "post",
        "/api/study-sessions",
        201,
        json={"minutes": 30, "studied_on": yesterday, "skill_id": account.skill_id("sql")},
    )
    quiz = account.ok("post", "/api/quizzes", 201, json={"skill_id": account.skill_id("sql"), "count": 2})
    account.ok("post", f"/api/quizzes/{quiz['id']}/attempts", 201, json={"answers": {}})
    us = account.set_skill("sql", 1)
    account.ok("patch", f"/api/me/skills/{us['id']}", json={"level": 2})
    data = account.ok("get", "/api/analytics?weeks=4")
    assert data["totals"]["study_minutes_all_time"] == 70
    assert data["totals"]["tasks_completed_all_time"] == 1
    assert data["totals"]["quiz_attempts"] == 1 and data["totals"]["average_quiz_percent"] == 0.0
    assert data["totals"]["skills_improved_window"] == 1
    assert data["consistency"]["current_streak_days"] == 2 and data["consistency"]["active_days_last_28"] == 2
    assert sum(w["minutes"] for w in data["weekly"]) == 70
    assert data["roadmaps"][0]["done"] == 1
    assert {s["skill"] for s in data["study_by_skill"]} == {"SQL"} or data["study_by_skill"]
    assert data["skill_timeline"][0]["skill"] == "SQL" and [
        p["level"] for p in data["skill_timeline"][0]["points"]
    ] == [1, 2]
    dash = account.ok("get", "/api/dashboard")
    assert (
        dash["onboarding_completed"]
        and dash["next_tasks"]
        and dash["gap"]["role"]["title"] == "Backend Developer"
    )
    assert dash["this_week"]["goal_minutes"] == 60 and dash["streak_days"] == 2


def test_study_session_validation(account: Account) -> None:
    future = (date.today() + timedelta(days=5)).isoformat()
    assert account.post("/api/study-sessions", json={"minutes": 30, "studied_on": future}).status_code == 422
    assert account.post("/api/study-sessions", json={"minutes": 0}).status_code == 422
    account.ok("post", "/api/study-sessions", 201, json={"minutes": 900})
    assert account.post("/api/study-sessions", json={"minutes": 600}).status_code == 422  # > 24 h in one day
    session = account.ok("get", "/api/study-sessions")[0]
    account.ok("delete", f"/api/study-sessions/{session['id']}", 204)


def test_streak_calculation() -> None:
    today = date(2026, 12, 16)
    days = {today - timedelta(days=k) for k in (1, 2, 3, 7, 8)}
    assert streaks(days, today) == (3, 3)
    assert streaks(set(), today) == (0, 0)
    assert streaks({today}, today) == (1, 1)
    assert streaks({today - timedelta(days=2)}, today) == (0, 1)


# --------------------------------------------------------------------------- isolation (IDOR)


def test_learners_cannot_reach_each_others_data(make_account: Callable[..., Account]) -> None:
    alice, mallory = make_account(), make_account()
    alice.onboard()
    rm = alice.roadmap()
    task, phase = all_tasks(rm)[0], rm["phases"][0]
    us = alice.set_skill("sql", 2)
    evidence = alice.ok(
        "post", f"/api/me/skills/{alice.skill_id('sql')}/evidence", 201, json={"title": "Notes"}
    )
    quiz = alice.ok("post", "/api/quizzes", 201, json={"skill_id": alice.skill_id("sql"), "count": 1})
    project = make_project(alice)
    file_id = upload(alice, project["id"], "a.png", PNG).json()["id"]
    alice.ok("post", "/api/study-sessions", 201, json={"minutes": 10})
    session_id = alice.ok("get", "/api/study-sessions")[0]["id"]
    tutor = alice.ok("post", "/api/tutor/explain", json={"question": "joins?"})

    rid = rm["id"]
    attempts = [
        ("get", f"/api/roadmaps/{rid}"),
        ("patch", f"/api/roadmaps/{rid}"),
        ("post", f"/api/roadmaps/{rid}/pause"),
        ("delete", f"/api/roadmaps/{rid}?confirm=true"),
        ("get", f"/api/roadmaps/{rid}/events"),
        ("post", f"/api/roadmaps/{rid}/tasks/{task['id']}/status"),
        ("patch", f"/api/roadmaps/{rid}/tasks/{task['id']}"),
        ("put", f"/api/roadmaps/{rid}/phases/{phase['id']}/order"),
        ("post", f"/api/roadmaps/{rid}/regenerate"),
        ("patch", f"/api/me/skills/{us['id']}"),
        ("delete", f"/api/me/skills/{us['id']}"),
        ("delete", f"/api/me/evidence/{evidence['id']}"),
        ("get", f"/api/quizzes/{quiz['id']}"),
        ("post", f"/api/quizzes/{quiz['id']}/attempts"),
        ("delete", f"/api/quizzes/{quiz['id']}"),
        ("post", f"/api/quizzes/{quiz['id']}/questions/{quiz['questions'][0]['id']}/flag"),
        ("get", f"/api/projects/{project['id']}"),
        ("put", f"/api/projects/{project['id']}"),
        ("delete", f"/api/projects/{project['id']}"),
        ("get", f"/api/projects/{project['id']}/files/{file_id}"),
        ("delete", f"/api/projects/{project['id']}/files/{file_id}"),
        ("delete", f"/api/study-sessions/{session_id}"),
        ("delete", f"/api/tutor/history/{tutor['id']}"),
    ]
    bodies: dict[str, Any] = {
        "patch": {},
        "put": {"title": "x", "task_ids": []},
        "post": {"status": "done", "answers": {}, "all_phases": True},
    }
    for method, path in attempts:
        kwargs = {"json": bodies[method]} if method in bodies else {}
        r = getattr(mallory, method)(path, **kwargs)
        assert r.status_code in (404, 422), (method, path, r.status_code, r.text)
        assert r.status_code == 404 or method in ("put", "patch"), (method, path, r.status_code)
    # Mallory cannot attach Alice's objects to her own records either.
    assert (
        mallory.post("/api/projects", json={"title": "x", "roadmap_task_id": task["id"]}).status_code == 404
    )
    assert mallory.post("/api/study-sessions", json={"minutes": 5, "task_id": task["id"]}).status_code == 404
    assert (
        mallory.post(
            "/api/tutor/review", json={"answer": "x", "quiz_question_id": quiz["questions"][0]["id"]}
        ).status_code
        == 404
    )
    # Mallory's lists are empty and Alice's data is untouched.
    for path in (
        "/api/roadmaps",
        "/api/quizzes",
        "/api/projects",
        "/api/me/skills",
        "/api/study-sessions",
        "/api/tutor/history",
    ):
        assert mallory.ok("get", path) == [], path
    assert alice.ok("get", f"/api/roadmaps/{rid}")["id"] == rid
    assert len(alice.ok("get", "/api/projects")[0]["files"]) == 1


def test_endpoints_require_authentication(client: TestClient) -> None:
    for path in (
        "/api/profile",
        "/api/me/skills",
        "/api/roadmaps",
        "/api/quizzes",
        "/api/projects",
        "/api/analytics",
        "/api/dashboard",
        "/api/account/export",
        "/api/catalog/roles",
        "/api/gap",
    ):
        assert client.get(path).status_code == 401, path
    assert client.get("/api/roadmaps", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_admin_can_curate_catalogue(make_account: Callable[..., Account]) -> None:
    admin = make_account()
    with session_scope() as db:
        user = db.scalar(select(User).where(User.email == admin.email))
        assert user is not None
        user.role = "admin"
    category = admin.ok("get", "/api/catalog/categories")[0]["id"]
    skill = admin.ok(
        "post", "/api/catalog/skills", 201, json={"name": "Go", "category_id": category, "curated": True}
    )
    assert skill["is_custom"] is False
    other = make_account()
    assert any(s["slug"] == "go" for s in other.ok("get", "/api/catalog/skills"))


# --------------------------------------------------------------------------- export and deletion


def test_export_contains_only_own_data_and_no_secrets(make_account: Callable[..., Account]) -> None:
    alice, bob = make_account(), make_account()
    alice.onboard()
    alice.set_skill("python", 2)
    alice.roadmap()
    make_project(alice)
    bob.set_skill("sql", 4)
    r = alice.get("/api/account/export")
    assert r.status_code == 200 and r.headers["content-disposition"].startswith("attachment;")
    data = json.loads(r.content)
    assert data["account"]["email"] == alice.email
    assert data["profile"]["onboarding_completed"] is True
    assert len(data["skills"]) == 1 and data["roadmap_tasks"] and data["projects"]
    raw = r.text
    assert "password_hash" not in raw and "token_hash" not in raw and bob.email not in raw
    assert "argon2" not in raw


def test_account_deletion_removes_everything(
    make_account: Callable[..., Account], client: TestClient
) -> None:
    alice, bob = make_account(), make_account()
    alice.onboard()
    rm = alice.roadmap()
    alice.ok(
        "post", f"/api/roadmaps/{rm['id']}/tasks/{all_tasks(rm)[0]['id']}/status", json={"status": "done"}
    )
    project = make_project(alice)
    upload(alice, project["id"], "a.png", PNG)
    bob.set_skill("sql", 1)
    assert alice.post("/api/auth/delete-account", json={"password": "Wrong-password-1"}).status_code == 400
    assert alice.post("/api/auth/delete-account", json={"password": STRONG_PASSWORD}).status_code == 204
    assert alice.get("/api/profile").status_code == 401
    assert (
        client.post("/api/auth/login", json={"email": alice.email, "password": STRONG_PASSWORD}).status_code
        == 401
    )
    with session_scope() as db:
        for model in (UserSkill, RoadmapTask, StudySession, Project):
            assert (
                db.scalar(select(func.count()).select_from(model).where(model.user_id == alice_id(db, alice)))
                == 0
            )  # type: ignore[attr-defined]
        assert db.scalar(select(func.count()).select_from(UserSkill)) == 1  # Bob's data untouched
        deleted = db.scalar(select(AuditEvent).where(AuditEvent.action == "auth.account_deleted"))
        assert deleted is not None and alice.email not in json.dumps(deleted.details)


def alice_id(db: Any, account: Account) -> Any:
    import uuid

    return uuid.UUID(account.user_id)


# --------------------------------------------------------------------------- platform security


def test_registration_rate_limit(client: TestClient) -> None:
    codes = [
        client.post(
            "/api/auth/register", json={"email": f"rl{i}@example.com", "password": STRONG_PASSWORD}
        ).status_code
        for i in range(6)
    ]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_security_headers_and_body_limit(client: TestClient, account: Account) -> None:
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    big = account.post(
        "/api/tutor/explain",
        content=b"x" * 300_000,
        headers={**account.headers, "Content-Type": "application/json"},
    )
    assert big.status_code == 413


def test_readiness_reports_catalogue(client: TestClient) -> None:
    ready = client.get("/api/health/ready").json()
    assert ready["status"] == "ok" and ready["checks"]["catalog"] == {"skills": 30, "roles": 8}
    assert ready["checks"]["ai"]["configured"] is False


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-api03-abcdefghijklmnopqrstuvwxyz012345",
        "AIzaSyD-abcdefghijklmnopqrstuvwxyz0123456",
        "postgresql://skillpath:hunter2-secret@db.internal/skillpath",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlLXZhbHVl",
    ],
)
def test_logs_are_redacted(secret: str) -> None:
    record = logging.LogRecord("skillpath", logging.ERROR, __file__, 1, "failure: %s", (secret,), None)
    RedactingFilter().filter(record)
    assert "[REDACTED]" in record.getMessage()
    assert "hunter2" not in record.getMessage() and "abcdefghijklmnop" not in record.getMessage()
