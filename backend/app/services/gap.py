"""Explainable skill-gap analysis.

The calculation is deliberately simple so a learner can check it by hand (``METHOD`` is shown in the UI):

* Every role requirement has a required level R (1-4), an importance (core or optional) and a weight w
  (core 1.0, optional 0.5 in the curated catalogue).
* The learner's level L (0-4) is their own self-assessment. Coverage = min(L, R) / R.
* Status: ``missing`` (L = 0), ``needs_improvement`` (0 < L < R), ``self_reported`` (L >= R, no evidence) or
  ``demonstrated`` (L >= R and at least one piece of evidence: a linked project, an evidence link, or a passed
  quiz on that skill). Evidence is recorded by the learner and is NOT verified by SkillPath.
* Readiness = weighted average coverage of the CORE skills, as a percentage. Optional skills are reported
  separately and never lower readiness.
* Priority = w × (R − L) / R, plus 0.1 × w when the learner's confidence is 1-2 out of 5, or 0.15 × w for a
  requirement met only by self-assessment (to suggest adding evidence). Gaps are ordered by priority, then core
  before optional, then by the size of the gap.
* Estimated hours = (R − L) × the skill's hours-per-level planning estimate.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    LEVELS,
    CareerRole,
    Project,
    Quiz,
    QuizAttempt,
    RoleSkill,
    Skill,
    SkillEvidence,
    UserSkill,
)

METHOD = [
    "Your level for each skill is your own self-assessment on a 0-4 scale (None, Beginner, Intermediate, Advanced, Expert). SkillPath does not verify it.",
    "Coverage of a requirement = your level divided by the required level, capped at 100%.",
    "Readiness = the weighted average coverage of the role's core skills. Optional skills are shown separately and never lower it.",
    "A requirement counts as 'demonstrated' only when your level meets it AND you have recorded evidence for that skill (a project, an evidence link or a passed quiz). Evidence is recorded by you and is not verified.",
    "Priority = weight × (required − current) / required, with a small boost for skills you rated with low confidence, and a small priority for requirements met only by self-assessment (add evidence).",
    "Estimated hours = levels missing × the skill's planning estimate of hours per level. Real learning time varies a lot between people.",
]

DISCLAIMER = (
    "This is a planning aid based on your own self-assessment and a curated reference profile. It is not a "
    "verified qualification, an assessment by an employer, or a prediction of hiring outcomes."
)


@dataclass
class Evidence:
    links: int = 0
    projects: int = 0
    quizzes_passed: int = 0
    best_quiz_percent: float | None = None

    @property
    def any(self) -> bool:
        return bool(self.links or self.projects or self.quizzes_passed)

    def as_dict(self) -> dict[str, Any]:
        return {
            "links": self.links,
            "projects": self.projects,
            "quizzes_passed": self.quizzes_passed,
            "best_quiz_percent": self.best_quiz_percent,
            "has_evidence": self.any,
        }


@dataclass
class GapItem:
    skill_id: uuid.UUID
    skill_name: str
    skill_slug: str
    category: str
    importance: str
    weight: float
    required_level: int
    current_level: int
    confidence: int | None
    evidence: Evidence
    hours_per_level: float
    coverage: float = 0.0
    status: str = ""
    priority: float = 0.0
    low_confidence: bool = False
    estimated_hours: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "skill_id": str(self.skill_id),
            "skill_name": self.skill_name,
            "skill_slug": self.skill_slug,
            "category": self.category,
            "importance": self.importance,
            "weight": self.weight,
            "required_level": self.required_level,
            "required_label": LEVELS[self.required_level],
            "current_level": self.current_level,
            "current_label": LEVELS[self.current_level],
            "confidence": self.confidence,
            "low_confidence": self.low_confidence,
            "coverage": round(self.coverage, 4),
            "status": self.status,
            "priority": round(self.priority, 3),
            "priority_band": priority_band(self.priority),
            "estimated_hours": round(self.estimated_hours, 1),
            "evidence": self.evidence.as_dict(),
            "reasons": self.reasons,
        }


def priority_band(priority: float) -> str:
    if priority >= 0.6:
        return "high"
    if priority >= 0.3:
        return "medium"
    if priority > 0:
        return "low"
    return "none"


def evaluate(item: GapItem) -> GapItem:
    """Apply the documented formula to one requirement (pure function, unit-tested)."""
    r, lvl, w = item.required_level, item.current_level, item.weight
    item.coverage = min(lvl, r) / r if r else 1.0
    gap = max(0, r - lvl)
    item.low_confidence = item.confidence is not None and item.confidence <= 2 and lvl > 0
    item.estimated_hours = gap * item.hours_per_level
    reasons: list[str] = []
    if lvl == 0:
        item.status = "missing"
        reasons.append(f"Not in your skill profile yet (required: {LEVELS[r]}).")
    elif lvl < r:
        item.status = "needs_improvement"
        reasons.append(f"You rated yourself {LEVELS[lvl]}; the role profile asks for {LEVELS[r]}.")
    elif item.evidence.any:
        item.status = "demonstrated"
        reasons.append("Your self-assessment meets the requirement and you recorded evidence for it.")
    else:
        item.status = "self_reported"
        reasons.append(
            "Meets the requirement by self-assessment only. Add a project, link or quiz result as evidence."
        )
    priority = w * gap / r if r else 0.0
    if item.low_confidence:
        priority += 0.1 * w
        reasons.append("You rated your confidence low, so a refresher is suggested.")
    if item.status == "self_reported":
        priority += 0.15 * w
    item.priority = min(priority, 1.5)
    item.reasons = reasons
    return item


def evidence_by_skill(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, Evidence]:
    result: dict[uuid.UUID, Evidence] = {}

    def get(skill_id: uuid.UUID) -> Evidence:
        return result.setdefault(skill_id, Evidence())

    for skill_id, count in db.execute(
        select(SkillEvidence.skill_id, func.count())
        .where(SkillEvidence.user_id == user_id)
        .group_by(SkillEvidence.skill_id)
    ):
        get(skill_id).links = int(count)
    for (skill_ids,) in db.execute(select(Project.skill_ids).where(Project.user_id == user_id)):
        for raw in skill_ids or []:
            try:
                get(uuid.UUID(str(raw))).projects += 1
            except ValueError:
                continue
    rows = db.execute(
        select(
            Quiz.skill_id, func.max(QuizAttempt.percent), func.count().filter(QuizAttempt.passed.is_(True))
        )
        .join(QuizAttempt, QuizAttempt.quiz_id == Quiz.id)
        .where(Quiz.user_id == user_id, Quiz.skill_id.is_not(None))
        .group_by(Quiz.skill_id)
    )
    for skill_id, best, passed in rows:
        ev = get(skill_id)
        ev.best_quiz_percent = round(float(best), 1) if best is not None else None
        ev.quizzes_passed = int(passed or 0)
    return result


def analyse(db: Session, user_id: uuid.UUID, role: CareerRole) -> dict[str, Any]:
    requirements = db.execute(
        select(RoleSkill, Skill)
        .join(Skill, Skill.id == RoleSkill.skill_id)
        .where(RoleSkill.role_id == role.id)
    ).all()
    mine = {us.skill_id: us for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))}
    evidence = evidence_by_skill(db, user_id)
    items: list[GapItem] = []
    for rs, skill in requirements:
        us = mine.get(skill.id)
        items.append(
            evaluate(
                GapItem(
                    skill_id=skill.id,
                    skill_name=skill.name,
                    skill_slug=skill.slug,
                    category=skill.category.name,
                    importance=rs.importance,
                    weight=rs.weight,
                    required_level=max(1, min(4, rs.required_level)),
                    current_level=us.level if us else 0,
                    confidence=us.confidence if us else None,
                    evidence=evidence.get(skill.id, Evidence()),
                    hours_per_level=skill.hours_per_level,
                )
            )
        )
    items.sort(
        key=lambda i: (
            -i.priority,
            i.importance != "core",
            -(i.required_level - i.current_level),
            i.skill_name,
        )
    )
    return summarise(role, items, extra_strengths(db, user_id, mine, {i.skill_id for i in items}))


def summarise(role: CareerRole, items: list[GapItem], strengths: list[dict[str, Any]]) -> dict[str, Any]:
    core = [i for i in items if i.importance == "core"]
    optional = [i for i in items if i.importance != "core"]

    def weighted(group: list[GapItem], evidence_only: bool = False) -> float | None:
        total = sum(i.weight for i in group)
        if not total:
            return None
        got = sum(i.weight * i.coverage for i in group if not evidence_only or i.evidence.any)
        return round(100 * got / total, 1)

    def counts(group: list[GapItem]) -> dict[str, int]:
        out = {"demonstrated": 0, "self_reported": 0, "needs_improvement": 0, "missing": 0}
        for i in group:
            out[i.status] += 1
        return out

    return {
        "role": {
            "id": str(role.id),
            "title": role.title,
            "slug": role.slug,
            "is_curated": role.owner_user_id is None,
        },
        "readiness_percent": weighted(core) or 0.0,
        "evidence_backed_percent": weighted(core, evidence_only=True) or 0.0,
        "optional_coverage_percent": weighted(optional),
        "core_counts": counts(core),
        "optional_counts": counts(optional),
        "estimated_hours_core": round(sum(i.estimated_hours for i in core), 1),
        "estimated_hours_optional": round(sum(i.estimated_hours for i in optional), 1),
        "items": [i.as_dict() for i in items],
        "priorities": [i.as_dict() for i in items if i.priority > 0][:8],
        "strengths": strengths,
        "method": METHOD,
        "disclaimer": DISCLAIMER,
    }


def extra_strengths(
    db: Session, user_id: uuid.UUID, mine: dict[uuid.UUID, UserSkill], role_skill_ids: set[uuid.UUID]
) -> list[dict[str, Any]]:
    extra = [us for sid, us in mine.items() if sid not in role_skill_ids and us.level >= 2]
    extra.sort(key=lambda us: (-us.level, us.skill.name))
    return [
        {
            "skill_id": str(us.skill_id),
            "skill_name": us.skill.name,
            "level": us.level,
            "label": LEVELS[us.level],
        }
        for us in extra[:8]
    ]
