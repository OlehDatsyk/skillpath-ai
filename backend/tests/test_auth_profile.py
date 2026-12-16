"""Registration, sessions, onboarding, profile editing and the skill profile."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import STRONG_PASSWORD, Account

CLIENT = {"X-SP-Client": "web"}


def test_register_creates_account_and_empty_profile(client: TestClient) -> None:
    r = client.post(
        "/api/auth/register",
        json={"email": "Ada@Example.com", "password": STRONG_PASSWORD, "full_name": "  Ada   Lovelace "},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["user"]["email"] == "ada@example.com"
    assert data["user"]["full_name"] == "Ada Lovelace"
    assert data["user"]["role"] == "learner"
    assert "sp_refresh" in r.cookies
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}).json()
    assert me["profile"]["onboarding_completed"] is False
    assert "password_hash" not in str(me)


def test_register_rejects_weak_password_and_duplicates(client: TestClient) -> None:
    weak = client.post("/api/auth/register", json={"email": "weak@example.com", "password": "short"})
    assert weak.status_code == 422
    ok = client.post("/api/auth/register", json={"email": "dup@example.com", "password": STRONG_PASSWORD})
    assert ok.status_code == 201
    again = client.post("/api/auth/register", json={"email": "DUP@example.com", "password": STRONG_PASSWORD})
    assert again.status_code == 409


def test_login_refresh_rotation_and_logout(client: TestClient, account: Account) -> None:
    bad = client.post("/api/auth/login", json={"email": account.email, "password": "Wrong-password-1"})
    assert bad.status_code == 401
    good = client.post("/api/auth/login", json={"email": account.email, "password": STRONG_PASSWORD})
    assert good.status_code == 200
    old_cookie = good.cookies["sp_refresh"]
    assert client.post("/api/auth/refresh").status_code == 403  # missing client header (CSRF guard)
    refreshed = client.post("/api/auth/refresh", headers=CLIENT)
    assert refreshed.status_code == 200
    # Reusing the rotated token revokes the whole family.
    client.cookies.clear()
    client.cookies.set("sp_refresh", old_cookie)
    assert client.post("/api/auth/refresh", headers=CLIENT).status_code == 401
    assert client.post("/api/auth/logout", headers=CLIENT).status_code == 204


def test_login_lockout_after_repeated_failures(
    client: TestClient, account: Account, settings_env: Callable[..., None]
) -> None:
    settings_env(RATE_LIMIT_ENABLED="false")
    for _ in range(10):
        client.post("/api/auth/login", json={"email": account.email, "password": "Wrong-password-1"})
    locked = client.post("/api/auth/login", json={"email": account.email, "password": STRONG_PASSWORD})
    assert locked.status_code == 401


def test_change_password_invalidates_old_tokens(client: TestClient, account: Account) -> None:
    r = account.post(
        "/api/auth/change-password",
        json={"current_password": STRONG_PASSWORD, "new_password": "Another-Strong-99"},
    )
    assert r.status_code == 200
    assert account.get("/api/profile").status_code == 401
    account.token = r.json()["access_token"]
    assert account.get("/api/profile").status_code == 200


def test_onboarding_saves_every_answer_and_initial_skills(account: Account) -> None:
    python_id = account.skill_id("python")
    profile = account.onboard(
        skills=[
            {"skill_id": python_id, "level": 2, "confidence": 4},
            {"skill_id": python_id, "level": 3, "confidence": 1},
        ]
    )
    assert profile["onboarding_completed"] is True
    assert profile["weekly_hours"] == 6
    assert profile["preferred_formats"] == ["hands_on", "reading"]
    assert profile["study_days"] == ["mon", "wed", "sat"]
    assert profile["target_weeks"] == 12
    assert profile["target_role_id"] == account.role_id("backend-developer")
    skills = account.ok("get", "/api/me/skills")
    assert len(skills) == 1 and skills[0]["level"] == 2  # duplicate entries ignored
    assert skills[0]["self_reported"] is True
    history = account.ok("get", "/api/me/skill-history")
    assert history[0]["source"] == "onboarding"


def test_onboarding_validation(account: Account) -> None:
    base = {"weekly_hours": 5, "target_weeks": 10, "preferred_formats": ["hands_on"]}
    assert account.post("/api/profile/onboarding", json={**base, "preferred_formats": []}).status_code == 422
    assert (
        account.post("/api/profile/onboarding", json={**base, "preferred_formats": ["telepathy"]}).status_code
        == 422
    )
    assert account.post("/api/profile/onboarding", json={**base, "weekly_hours": 0}).status_code == 422
    assert account.post("/api/profile/onboarding", json={**base, "weekly_hours": 100}).status_code == 422
    assert account.post("/api/profile/onboarding", json={**base, "study_days": ["funday"]}).status_code == 422
    unknown_role = {**base, "target_role_id": "00000000-0000-0000-0000-000000000000"}
    assert account.post("/api/profile/onboarding", json=unknown_role).status_code == 404


def test_learners_with_different_needs_get_different_profiles(make_account: Callable[..., Account]) -> None:
    newcomer, experienced = make_account(), make_account()
    a = newcomer.onboard(experience_level="new", weekly_hours=3, preferred_formats=["video", "quizzes"])
    b = experienced.onboard(
        "devops-engineer", experience_level="experienced", weekly_hours=12, preferred_formats=["projects"]
    )
    assert (a["weekly_hours"], a["preferred_formats"]) != (b["weekly_hours"], b["preferred_formats"])
    assert a["experience_level"] == "new" and b["experience_level"] == "experienced"


def test_profile_update_and_clear_target(account: Account) -> None:
    account.onboard()
    updated = account.ok(
        "put",
        "/api/profile",
        json={"weekly_hours": 9.5, "explanation_level": "advanced", "clear_target_role": True},
    )
    assert updated["weekly_hours"] == 9.5
    assert updated["explanation_level"] == "advanced"
    assert updated["target_role_id"] is None
    assert account.put("/api/profile", json={"explanation_level": "genius"}).status_code == 422


def test_skill_create_edit_history_and_remove(account: Account) -> None:
    us = account.set_skill("sql", 1, confidence=2)
    assert us["level_label"] == "Beginner"
    edited = account.ok(
        "patch",
        f"/api/me/skills/{us['id']}",
        json={"level": 3, "notes": "Finished joins chapter", "last_practiced_on": "2026-12-01"},
    )
    assert (
        edited["level"] == 3
        and edited["notes"] == "Finished joins chapter"
        and edited["last_practiced_on"] == "2026-12-01"
    )
    assert account.patch(f"/api/me/skills/{us['id']}", json={"level": 5}).status_code == 422
    assert account.patch(f"/api/me/skills/{us['id']}", json={"confidence": 0}).status_code == 422
    history = account.ok("get", "/api/me/skill-history")
    assert [h["new_level"] for h in history] == [3, 1]
    account.ok("delete", f"/api/me/skills/{us['id']}", 204)
    assert account.ok("get", "/api/me/skills") == []
    assert account.ok("get", "/api/me/skill-history")[0]["source"] == "removed"


def test_evidence_links_are_validated_and_never_verified(account: Account) -> None:
    skill = account.skill_id("python")
    ev = account.ok(
        "post",
        f"/api/me/skills/{skill}/evidence",
        201,
        json={"kind": "link", "title": "Kata solutions", "url": "https://example.com/katas"},
    )
    assert ev["verified"] is False
    for bad in ("javascript:alert(1)", "ftp://example.com/x", "https://user:pass@example.com/", "not a url"):
        assert (
            account.post(f"/api/me/skills/{skill}/evidence", json={"title": "x", "url": bad}).status_code
            == 422
        )
    assert len(account.ok("get", f"/api/me/skills/{skill}/evidence")) == 1
    account.ok("delete", f"/api/me/evidence/{ev['id']}", 204)


def test_custom_skill_and_role_are_private(make_account: Callable[..., Account]) -> None:
    alice, bob = make_account(), make_account()
    category = alice.ok("get", "/api/catalog/categories")[0]["id"]
    skill = alice.ok(
        "post",
        "/api/catalog/skills",
        201,
        json={"name": "Rust", "category_id": category, "topics": ["Ownership", "Borrowing"]},
    )
    assert skill["is_custom"] is True
    assert (
        alice.post("/api/catalog/skills", json={"name": "Python", "category_id": category}).status_code == 409
    )
    role = alice.ok(
        "post",
        "/api/catalog/roles",
        201,
        json={
            "title": "Systems tinkerer",
            "requirements": [
                {"skill_id": skill["id"], "required_level": 2},
                {"skill_id": alice.skill_id("git"), "importance": "optional", "required_level": 1},
            ],
        },
    )
    assert role["is_custom"] and len(role["requirements"]) == 2
    assert all(s["slug"] != "rust" for s in bob.ok("get", "/api/catalog/skills"))
    assert bob.get(f"/api/catalog/roles/{role['id']}").status_code == 404
    assert bob.post("/api/me/skills", json={"skill_id": skill["id"], "level": 1}).status_code == 404
    # Curated catalogue is read-only for learners.
    curated = alice.role_id("data-analyst")
    assert (
        alice.put(
            f"/api/catalog/roles/{curated}",
            json={"title": "Renamed role", "requirements": [{"skill_id": skill["id"], "required_level": 1}]},
        ).status_code
        == 403
    )
    assert alice.delete(f"/api/catalog/skills/{alice.skill_id('sql')}").status_code == 403
    assert (
        alice.post(
            "/api/catalog/roles",
            json={
                "title": "Curated attempt",
                "curated": True,
                "requirements": [{"skill_id": skill["id"], "required_level": 1}],
            },
        ).status_code
        == 403
    )


def test_catalogue_roles_are_labelled_reference_information(account: Account) -> None:
    roles = account.ok("get", "/api/catalog/roles")
    assert len(roles) == 8
    for summary in roles:
        role = account.ok("get", f"/api/catalog/roles/{summary['id']}")
        assert role["responsibilities"] and role["learning_areas"] and role["example_projects"]
        assert "not a job description" in role["reference_note"] and "salary" in role["reference_note"]
        assert any(r["importance"] == "core" for r in role["requirements"])
        text = str(role).lower()
        assert "$" not in text and "guarantee" not in text


def test_long_profile_is_bounded(account: Account) -> None:
    for skill in account.ok("get", "/api/catalog/skills"):
        account.ok("post", "/api/me/skills", 201, json={"skill_id": skill["id"], "level": 2})
    assert len(account.ok("get", "/api/me/skills")) == 30
    assert account.put("/api/profile", json={"experience_summary": "x" * 4001}).status_code == 422
