"""Skill-gap calculation: the documented formula, statuses, evidence, optional skills and role differences."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import pytest

from app.services.gap import Evidence, GapItem, evaluate, priority_band
from tests.conftest import Account


def item(
    required: int,
    current: int,
    *,
    importance: str = "core",
    confidence: int | None = 3,
    evidence: Evidence | None = None,
) -> GapItem:
    return evaluate(
        GapItem(
            skill_id=uuid.uuid4(),
            skill_name="X",
            skill_slug="x",
            category="c",
            importance=importance,
            weight=1.0 if importance == "core" else 0.5,
            required_level=required,
            current_level=current,
            confidence=confidence,
            evidence=evidence or Evidence(),
            hours_per_level=10,
        )
    )


def test_missing_skill() -> None:
    i = item(3, 0)
    assert (i.status, i.coverage, i.priority, i.estimated_hours) == ("missing", 0.0, 1.0, 30)


def test_partially_developed_skill() -> None:
    i = item(3, 1)
    assert i.status == "needs_improvement"
    assert i.coverage == pytest.approx(1 / 3)
    assert i.priority == pytest.approx(2 / 3)
    assert i.estimated_hours == 20


def test_completed_skill_without_evidence_is_only_self_reported() -> None:
    i = item(2, 3)
    assert i.status == "self_reported"
    assert i.coverage == 1.0
    assert i.priority == pytest.approx(0.15)
    assert "self-assessment" in i.reasons[0]


def test_completed_skill_with_evidence_is_demonstrated() -> None:
    i = item(2, 2, evidence=Evidence(projects=1))
    assert (i.status, i.priority, i.estimated_hours) == ("demonstrated", 0.0, 0)
    assert priority_band(i.priority) == "none"


def test_low_confidence_raises_priority() -> None:
    sure, unsure = item(3, 2, confidence=4), item(3, 2, confidence=1)
    assert unsure.priority == pytest.approx(sure.priority + 0.1)
    assert unsure.low_confidence and not sure.low_confidence


def test_optional_skills_weigh_less() -> None:
    assert item(2, 0, importance="optional").priority == pytest.approx(0.5)
    assert item(2, 0).priority == pytest.approx(1.0)


def test_formula_is_consistent_for_the_same_inputs() -> None:
    assert item(3, 1).as_dict() | {"skill_id": ""} == item(3, 1).as_dict() | {"skill_id": ""}


def test_api_gap_for_target_role_explains_method(account: Account) -> None:
    account.onboard("backend-developer")
    gap = account.ok("get", "/api/gap")
    assert gap["role"]["title"] == "Backend Developer"
    assert gap["readiness_percent"] == 0.0
    assert gap["core_counts"]["missing"] == 9
    assert len(gap["method"]) >= 5 and "not a verified qualification" in gap["disclaimer"]
    assert gap["priorities"][0]["priority_band"] == "high"


def test_readiness_follows_skill_changes_and_ignores_optional(account: Account) -> None:
    account.onboard("data-analyst")
    for slug in ("sql", "spreadsheets", "data_visualization", "communication"):
        account.set_skill(slug, 3)
    for slug in ("data_analysis", "statistics"):
        account.set_skill(slug, 1)
    gap = account.ok("get", "/api/gap")
    # Core: four at 100% + two at 50% over six equal weights = 83.3%.
    assert gap["readiness_percent"] == pytest.approx(83.3)
    assert gap["evidence_backed_percent"] == 0.0
    assert gap["core_counts"] == {"demonstrated": 0, "self_reported": 4, "needs_improvement": 2, "missing": 0}
    assert gap["optional_coverage_percent"] == 0.0
    account.set_skill("python", 2)  # optional skill: changes optional coverage only
    after = account.ok("get", "/api/gap")
    assert after["readiness_percent"] == gap["readiness_percent"]
    assert after["optional_coverage_percent"] > 0
    account.set_skill("statistics", 2)
    assert account.ok("get", "/api/gap")["readiness_percent"] > gap["readiness_percent"]


def test_evidence_turns_self_reported_into_demonstrated(account: Account) -> None:
    account.onboard("data-analyst")
    account.set_skill("sql", 3)
    sql = next(i for i in account.ok("get", "/api/gap")["items"] if i["skill_slug"] == "sql")
    assert sql["status"] == "self_reported"
    account.ok(
        "post",
        "/api/projects",
        201,
        json={"title": "Sales report", "skill_ids": [account.skill_id("sql")], "status": "completed"},
    )
    gap = account.ok("get", "/api/gap")
    sql = next(i for i in gap["items"] if i["skill_slug"] == "sql")
    assert sql["status"] == "demonstrated" and sql["evidence"]["projects"] == 1
    assert gap["evidence_backed_percent"] > 0


def test_different_target_roles_give_different_gaps(account: Account) -> None:
    account.set_skill("python", 3)
    account.set_skill("statistics", 3)
    ids = ",".join(account.role_id(s) for s in ("data-scientist", "frontend-developer"))
    rows = account.ok("get", f"/api/gap/compare?role_ids={ids}")
    by_role = {r["role"]["title"]: r["readiness_percent"] for r in rows}
    assert by_role["Data Scientist"] > by_role["Frontend Developer"] == 0.0


def test_gap_without_target_role_is_a_clear_404(account: Account) -> None:
    r = account.get("/api/gap")
    assert r.status_code == 404 and "career explorer" in r.json()["detail"]


def test_gap_strengths_list_skills_outside_the_role(make_account: Callable[..., Account]) -> None:
    learner = make_account()
    learner.onboard("frontend-developer")
    learner.set_skill("sql", 3)
    assert [s["skill_name"] for s in learner.ok("get", "/api/gap")["strengths"]] == ["SQL"]
