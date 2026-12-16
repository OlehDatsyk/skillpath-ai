"""Roadmap generation, scheduling, editing and — above all — progress preservation."""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import update

from app.db import session_scope
from app.models import Roadmap
from tests.conftest import Account, all_tasks


def setup_learner(account: Account, role: str = "backend-developer", **kw: Any) -> dict[str, Any]:
    account.onboard(role, **kw)
    account.set_skill("python", 1)
    account.set_skill("git", 2)  # meets requirement (self-reported)
    return account.roadmap()


def status(account: Account, roadmap_id: str, task_id: str, value: str, **body: Any) -> dict[str, Any]:
    return dict(
        account.ok(
            "post", f"/api/roadmaps/{roadmap_id}/tasks/{task_id}/status", json={"status": value, **body}
        )
    )


def test_initial_generation_has_every_part_of_a_plan(account: Account) -> None:
    rm = setup_learner(account)
    tasks = all_tasks(rm)
    kinds = Counter(t["kind"] for t in tasks)
    assert set(kinds) == {"topic", "exercise", "mini_project", "revision", "checkpoint"}
    assert rm["status"] == "active" and rm["source"] == "rules" and rm["role_title"] == "Backend Developer"
    assert len(rm["phases"]) >= 3
    assert all(p["title"].startswith(f"Phase {i + 1}") for i, p in enumerate(rm["phases"]))
    assert all(15 <= t["estimated_minutes"] <= 600 for t in tasks)
    assert rm["estimated_minutes_total"] == sum(t["estimated_minutes"] for t in tasks)
    assert rm["weeks"] and rm["weeks"][0]["week"] == 1
    # Python starts at Beginner, so its plan begins at the Intermediate topics; Git is already met → evidence task.
    titles = [t["title"] for t in tasks]
    assert not any(t.startswith("Python: Syntax") for t in titles)
    assert "Show your Git & version control skills" in titles
    assert rm["plan_notes"]


def test_weekly_budget_is_respected(account: Account) -> None:
    rm = setup_learner(account, weekly_hours=4)
    per_week: Counter[int] = Counter()
    for t in all_tasks(rm):
        per_week[t["week"]] += t["estimated_minutes"]
    oversized = {w: m for w, m in per_week.items() if m > 240}
    # A week can only exceed the budget when it holds a single task bigger than the budget.
    for week in oversized:
        assert sum(1 for t in all_tasks(rm) if t["week"] == week) == 1
    weeks = sorted(per_week)
    assert weeks == list(range(1, weeks[-1] + 1)) or weeks[0] == 1
    due = [t["due_date"] for t in all_tasks(rm)]
    assert due == sorted(due)


def test_infeasible_target_is_reported_not_truncated(account: Account) -> None:
    account.onboard("full-stack-developer", weekly_hours=1, target_weeks=2)
    rm = account.roadmap()
    assert rm["feasibility"]["on_track"] is False
    assert rm["feasibility"]["weekly_hours_needed_for_target"] > 1
    assert "Nothing was removed" in rm["plan_notes"][0]
    assert len(all_tasks(rm)) > 20


def test_preferences_shape_the_plan(make_account: Callable[..., Account]) -> None:
    newcomer, expert = make_account(), make_account()
    newcomer.onboard("data-analyst", experience_level="new", preferred_formats=["video"])
    expert.onboard("data-analyst", experience_level="experienced", preferred_formats=["reading"])
    a, b = newcomer.roadmap(), expert.roadmap()
    assert a["estimated_minutes_total"] > b["estimated_minutes_total"]
    assert "Watch" in all_tasks(a)[0]["description"]
    assert "Read the official documentation" in all_tasks(b)[0]["description"]


def test_optional_skills_can_be_left_out(account: Account) -> None:
    account.onboard()
    full = account.roadmap()
    core_only = account.roadmap(include_optional=False)
    assert len(all_tasks(core_only)) < len(all_tasks(full))


def test_complete_task_logs_study_time_and_reopen_keeps_it(account: Account) -> None:
    rm = setup_learner(account)
    task = all_tasks(rm)[0]
    after = status(account, rm["id"], task["id"], "done", actual_minutes=50)
    done = next(t for t in all_tasks(after) if t["id"] == task["id"])
    assert done["status"] == "done" and done["actual_minutes"] == 50 and done["completed_at"]
    assert after["done_count"] == 1
    sessions = account.ok("get", "/api/study-sessions")
    assert sessions[0]["minutes"] == 50 and sessions[0]["task_id"] == task["id"]
    reopened = status(account, rm["id"], task["id"], "todo")
    assert next(t for t in all_tasks(reopened) if t["id"] == task["id"])["completed_at"] is None
    assert len(account.ok("get", "/api/study-sessions")) == 1  # study time is never silently removed


def test_reorder_tasks_within_a_phase(account: Account) -> None:
    rm = setup_learner(account)
    phase = rm["phases"][0]
    ids = [t["id"] for t in phase["tasks"]]
    reordered = account.ok(
        "put", f"/api/roadmaps/{rm['id']}/phases/{phase['id']}/order", json={"task_ids": list(reversed(ids))}
    )
    assert [t["id"] for t in reordered["phases"][0]["tasks"]] == list(reversed(ids))
    assert (
        account.put(
            f"/api/roadmaps/{rm['id']}/phases/{phase['id']}/order", json={"task_ids": ids[:-1]}
        ).status_code
        == 422
    )
    assert (
        account.put(
            f"/api/roadmaps/{rm['id']}/phases/{phase['id']}/order", json={"task_ids": [*ids, ids[0]]}
        ).status_code
        == 422
    )


def test_edit_add_move_and_archive_tasks(account: Account) -> None:
    rm = setup_learner(account)
    first, second = rm["phases"][0], rm["phases"][1]
    task = first["tasks"][0]
    edited = account.ok(
        "patch",
        f"/api/roadmaps/{rm['id']}/tasks/{task['id']}",
        json={"title": "My own wording", "estimated_minutes": 45},
    )
    t = next(x for x in all_tasks(edited) if x["id"] == task["id"])
    assert t["title"] == "My own wording" and t["edited_by_user"] is True
    added = account.ok(
        "post",
        f"/api/roadmaps/{rm['id']}/tasks",
        201,
        json={"phase_id": first["id"], "title": "Read a blog post on ORMs", "position": 0},
    )
    assert added["phases"][0]["tasks"][0]["title"] == "Read a blog post on ORMs"
    assert added["phases"][0]["tasks"][0]["origin"] == "user"
    moved = account.ok(
        "patch",
        f"/api/roadmaps/{rm['id']}/tasks/{task['id']}",
        json={"phase_id": second["id"], "position": 0},
    )
    assert moved["phases"][1]["tasks"][0]["id"] == task["id"]
    archived = account.ok("delete", f"/api/roadmaps/{rm['id']}/tasks/{task['id']}")
    assert any(a["id"] == task["id"] for a in archived["archived_tasks"])
    restored = account.ok("post", f"/api/roadmaps/{rm['id']}/tasks/{task['id']}/restore")
    assert not restored["archived_tasks"]


def test_completed_task_cannot_be_removed_without_confirmation(account: Account) -> None:
    rm = setup_learner(account)
    task = all_tasks(rm)[0]
    status(account, rm["id"], task["id"], "done")
    r = account.delete(f"/api/roadmaps/{rm['id']}/tasks/{task['id']}")
    assert r.status_code == 409
    archived = account.ok("delete", f"/api/roadmaps/{rm['id']}/tasks/{task['id']}?confirm_completed=true")
    kept = next(a for a in archived["archived_tasks"] if a["id"] == task["id"])
    assert kept["status"] == "done" and kept["completed_at"]  # archived, not erased


def test_regeneration_preserves_progress_and_avoids_duplicates(account: Account) -> None:
    rm = setup_learner(account)
    phase = rm["phases"][0]
    done_task, busy_task, edited_task, plain_task = phase["tasks"][:4]
    status(account, rm["id"], done_task["id"], "done")
    status(account, rm["id"], busy_task["id"], "in_progress")
    account.ok(
        "patch", f"/api/roadmaps/{rm['id']}/tasks/{edited_task['id']}", json={"description": "My notes"}
    )
    account.ok(
        "post",
        f"/api/roadmaps/{rm['id']}/tasks",
        201,
        json={"phase_id": phase["id"], "title": "My extra task"},
    )

    result = account.ok("post", f"/api/roadmaps/{rm['id']}/regenerate", json={"phase_ids": [phase["id"]]})
    summary = result["regeneration"]
    assert (
        summary["kept_completed"] == 1
        and summary["kept_in_progress"] == 1
        and summary["kept_user_tasks"] == 2
    )
    tasks = {t["id"]: t for t in all_tasks(result)}
    assert tasks[done_task["id"]]["status"] == "done"
    assert tasks[busy_task["id"]]["status"] == "in_progress"
    assert tasks[edited_task["id"]]["description"] == "My notes"
    # Nothing changed in the skill profile, so the unstarted generated task is kept as it was: no churn.
    assert plain_task["id"] in tasks and summary["kept_unchanged"] >= 1
    assert summary["archived"] == 0 and summary["added"] == 0
    keys = Counter(t["title"] for t in all_tasks(result))
    assert all(n == 1 for n in keys.values()), keys  # no duplicate tasks
    assert result["version"] == 2
    events = account.ok("get", f"/api/roadmaps/{rm['id']}/events")
    assert events[0]["kind"] == "regenerated" and "kept 1 completed" in events[0]["summary"]


def test_regeneration_follows_new_skill_levels(account: Account) -> None:
    rm = setup_learner(account)
    python_tasks = [t for t in all_tasks(rm) if t["title"].startswith("Python:")]
    assert python_tasks
    done = python_tasks[0]
    status(account, rm["id"], done["id"], "done")
    account.set_skill("python", 3)  # now meets the requirement (self-reported)
    phase = next(p for p in rm["phases"] if any(t["id"] == done["id"] for t in p["tasks"]))
    result = account.ok("post", f"/api/roadmaps/{rm['id']}/regenerate", json={"phase_ids": [phase["id"]]})
    remaining = [t for t in all_tasks(result) if t["title"].startswith("Python:")]
    assert [t["id"] for t in remaining] == [
        done["id"]
    ]  # the completed one survives, unstarted ones are archived
    assert any(t["title"] == "Show your Python skills" for t in all_tasks(result))


def test_regenerating_twice_is_stable(account: Account) -> None:
    rm = setup_learner(account)
    first = account.ok("post", f"/api/roadmaps/{rm['id']}/regenerate", json={"all_phases": True})
    second = account.ok("post", f"/api/roadmaps/{rm['id']}/regenerate", json={"all_phases": True})
    assert sorted(t["title"] for t in all_tasks(first)) == sorted(t["title"] for t in all_tasks(second))


def test_pause_and_resume_shift_dates(account: Account) -> None:
    rm = setup_learner(account)
    target = rm["target_date"]
    first_due = all_tasks(rm)[0]["due_date"]
    paused = account.ok("post", f"/api/roadmaps/{rm['id']}/pause")
    assert paused["status"] == "paused"
    assert account.post(f"/api/roadmaps/{rm['id']}/pause").status_code == 409
    with session_scope() as db:  # pretend the pause started 10 days ago
        db.execute(
            update(Roadmap)
            .where(Roadmap.id == uuid.UUID(rm["id"]))
            .values(paused_at=datetime.now(UTC) - timedelta(days=10))
        )
    resumed = account.ok("post", f"/api/roadmaps/{rm['id']}/resume")
    assert resumed["status"] == "active" and resumed["paused_days_total"] == 10
    assert date.fromisoformat(resumed["target_date"]) == date.fromisoformat(target) + timedelta(days=10)
    assert date.fromisoformat(all_tasks(resumed)[0]["due_date"]) == date.fromisoformat(first_due) + timedelta(
        days=10
    )


def test_change_target_date_and_weekly_hours(account: Account) -> None:
    rm = setup_learner(account, weekly_hours=2)
    soon = (date.today() + timedelta(days=21)).isoformat()
    changed = account.ok(
        "post",
        f"/api/roadmaps/{rm['id']}/target-date",
        json={"target_date": soon, "adjust_weekly_hours": True},
    )
    assert changed["target_date"] == soon
    assert changed["weekly_hours"] > 2
    assert (
        account.post(f"/api/roadmaps/{rm['id']}/target-date", json={"target_date": "2020-01-01"}).status_code
        == 422
    )
    patched = account.ok("patch", f"/api/roadmaps/{rm['id']}", json={"weekly_hours": 20, "title": "Renamed"})
    assert patched["title"] == "Renamed" and patched["weekly_hours"] == 20
    assert max(t["week"] for t in all_tasks(patched)) < max(t["week"] for t in all_tasks(rm))


def test_roadmap_completes_and_reopens(account: Account) -> None:
    account.onboard("data-analyst")
    for slug, lvl in (
        ("sql", 3),
        ("spreadsheets", 3),
        ("data_analysis", 2),
        ("statistics", 2),
        ("data_visualization", 3),
        ("communication", 2),
    ):
        account.set_skill(slug, lvl)
    rm = account.roadmap(include_optional=False)
    for t in all_tasks(rm):
        latest = status(account, rm["id"], t["id"], "done")
    assert latest["status"] == "completed" and latest["completion_percent"] == 100.0
    reopened = status(account, rm["id"], all_tasks(rm)[0]["id"], "todo")
    assert reopened["status"] == "active"


def test_delete_roadmap_with_progress_needs_confirmation(account: Account) -> None:
    rm = setup_learner(account)
    status(account, rm["id"], all_tasks(rm)[0]["id"], "done")
    assert account.delete(f"/api/roadmaps/{rm['id']}").status_code == 409
    archived = account.ok("post", f"/api/roadmaps/{rm['id']}/archive")
    assert archived["status"] == "archived"
    assert account.post(f"/api/roadmaps/{rm['id']}/pause").status_code == 409  # archived = read-only
    account.ok("post", f"/api/roadmaps/{rm['id']}/restore")
    account.ok("delete", f"/api/roadmaps/{rm['id']}?confirm=true", 204)
    assert account.ok("get", "/api/study-sessions")  # logged time survives deletion


def test_nothing_to_plan_is_explained(account: Account) -> None:
    account.onboard("application-security-analyst")
    for slug, lvl in (
        ("web_security", 3),
        ("http_web", 3),
        ("networking", 2),
        ("linux_cli", 2),
        ("python", 2),
        ("docker", 1),
        ("cloud_fundamentals", 1),
        ("communication", 2),
        ("monitoring", 1),
    ):
        account.set_skill(slug, lvl)
        sid = account.skill_id(slug)
        account.ok("post", f"/api/me/skills/{sid}/evidence", 201, json={"title": "Write-up", "kind": "note"})
    r = account.post("/api/roadmaps", json={})
    assert r.status_code == 409 and "nothing to plan" in r.json()["detail"]


def test_large_roadmaps_are_bounded(account: Account, settings_env: Callable[..., None]) -> None:
    settings_env(MAX_TASKS_PER_ROADMAP="20")
    account.onboard("full-stack-developer")
    r = account.post("/api/roadmaps", json={})
    assert r.status_code == 409 and "too large" in r.json()["detail"]


def test_week_view(account: Account) -> None:
    rm = setup_learner(account)
    week = account.ok("get", f"/api/roadmaps/{rm['id']}/weeks/1")
    assert week["tasks"] and week["planned_minutes"] > 0 and week["starts_on"] == rm["start_date"]
