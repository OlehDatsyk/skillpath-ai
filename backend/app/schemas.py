"""Response serialisers. Outputs are plain dicts built explicitly, so no internal field leaks by accident."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.models import (
    LEVELS,
    CareerRole,
    EvidenceFile,
    LearnerProfile,
    Project,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    Roadmap,
    RoadmapPhase,
    RoadmapTask,
    Skill,
    SkillEvidence,
    User,
    UserSkill,
)


def iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    created_at: str | None


def user_out(user: User) -> UserOut:
    return UserOut(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        created_at=iso(user.created_at),
    )


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - token type name, not a secret
    expires_in: int
    user: UserOut


def profile_out(p: LearnerProfile | None) -> dict[str, Any] | None:
    if p is None:
        return None
    return {
        "experience_level": p.experience_level,
        "experience_summary": p.experience_summary,
        "current_role": p.current_role,
        "interests": p.interests or [],
        "career_goal": p.career_goal,
        "target_role_id": str(p.target_role_id) if p.target_role_id else None,
        "weekly_hours": p.weekly_hours,
        "study_days": p.study_days or [],
        "preferred_formats": p.preferred_formats or [],
        "target_weeks": p.target_weeks,
        "explanation_level": p.explanation_level,
        "onboarding_completed": p.onboarding_completed_at is not None,
        "onboarding_completed_at": iso(p.onboarding_completed_at),
        "updated_at": iso(p.updated_at),
    }


def skill_out(s: Skill) -> dict[str, Any]:
    return {
        "id": str(s.id),
        "slug": s.slug,
        "name": s.name,
        "category_id": str(s.category_id),
        "category": s.category.name if s.category else "",
        "description": s.description,
        "topics": s.topics or [],
        "hours_per_level": s.hours_per_level,
        "references": s.references or [],
        "is_custom": s.owner_user_id is not None,
    }


def role_out(r: CareerRole, detail: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(r.id),
        "slug": r.slug,
        "title": r.title,
        "family": r.family,
        "summary": r.summary,
        "is_custom": r.owner_user_id is not None,
        "core_count": sum(1 for q in r.requirements if q.importance == "core"),
        "optional_count": sum(1 for q in r.requirements if q.importance != "core"),
    }
    if detail:
        out.update(
            description=r.description,
            responsibilities=r.responsibilities or [],
            learning_areas=r.learning_areas or [],
            example_projects=r.example_projects or [],
            reference_note=r.reference_note,
            requirements=[
                {
                    "skill_id": str(q.skill_id),
                    "skill_name": q.skill.name,
                    "skill_slug": q.skill.slug,
                    "category": q.skill.category.name,
                    "importance": q.importance,
                    "required_level": q.required_level,
                    "required_label": LEVELS.get(q.required_level, ""),
                    "weight": q.weight,
                }
                for q in sorted(
                    r.requirements, key=lambda q: (q.importance != "core", -q.required_level, q.skill.name)
                )
            ],
        )
    return out


def user_skill_out(us: UserSkill, evidence_count: int = 0) -> dict[str, Any]:
    return {
        "id": str(us.id),
        "skill_id": str(us.skill_id),
        "skill_name": us.skill.name,
        "skill_slug": us.skill.slug,
        "category": us.skill.category.name,
        "is_custom_skill": us.skill.owner_user_id is not None,
        "level": us.level,
        "level_label": LEVELS.get(us.level, ""),
        "confidence": us.confidence,
        "notes": us.notes,
        "last_practiced_on": iso(us.last_practiced_on),
        "evidence_count": evidence_count,
        "self_reported": True,
        "updated_at": iso(us.updated_at),
    }


def evidence_out(e: SkillEvidence) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "skill_id": str(e.skill_id),
        "kind": e.kind,
        "title": e.title,
        "url": e.url,
        "description": e.description,
        "project_id": str(e.project_id) if e.project_id else None,
        "verified": False,
        "created_at": iso(e.created_at),
    }


def task_out(t: RoadmapTask, skill_names: dict[Any, str] | None = None) -> dict[str, Any]:
    return {
        "id": str(t.id),
        "phase_id": str(t.phase_id),
        "position": t.position,
        "week": t.week,
        "kind": t.kind,
        "title": t.title,
        "description": t.description,
        "skill_id": str(t.skill_id) if t.skill_id else None,
        "skill_name": (skill_names or {}).get(t.skill_id) if t.skill_id else None,
        "estimated_minutes": t.estimated_minutes,
        "status": t.status,
        "completed_at": iso(t.completed_at),
        "actual_minutes": t.actual_minutes,
        "due_date": iso(t.due_date),
        "origin": t.origin,
        "edited_by_user": t.edited_by_user,
        "archived_at": iso(t.archived_at),
        "archive_reason": t.archive_reason,
    }


def phase_out(p: RoadmapPhase, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    open_tasks = [t for t in tasks if not t["archived_at"]]
    done = [t for t in open_tasks if t["status"] == "done"]
    return {
        "id": str(p.id),
        "position": p.position,
        "title": p.title,
        "description": p.description,
        "skill_ids": p.skill_ids or [],
        "generation": p.generation,
        "tasks": open_tasks,
        "task_count": len(open_tasks),
        "done_count": len(done),
        "estimated_minutes": sum(t["estimated_minutes"] for t in open_tasks),
        "remaining_minutes": sum(
            t["estimated_minutes"] for t in open_tasks if t["status"] not in ("done", "skipped")
        ),
    }


def roadmap_summary(
    r: Roadmap, total: int = 0, done: int = 0, role_title: str | None = None
) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "title": r.title,
        "status": r.status,
        "role_id": str(r.role_id) if r.role_id else None,
        "role_title": role_title,
        "start_date": iso(r.start_date),
        "target_date": iso(r.target_date),
        "weekly_hours": r.weekly_hours,
        "paused_at": iso(r.paused_at),
        "paused_days_total": r.paused_days_total,
        "source": r.source,
        "ai_provider": r.ai_provider,
        "version": r.version,
        "task_count": total,
        "done_count": done,
        "completion_percent": round(100 * done / total, 1) if total else 0.0,
        "plan_notes": r.plan_notes or [],
        "gap_snapshot": r.gap_snapshot or {},
        "created_at": iso(r.created_at),
        "updated_at": iso(r.updated_at),
    }


def question_out(q: QuizQuestion, reveal: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(q.id),
        "position": q.position,
        "type": q.type,
        "prompt": q.prompt,
        "options": q.options or [],
        "points": q.points,
        "flagged": q.flagged_at is not None,
        "flag_reason": q.flag_reason,
    }
    if q.type == "practical":
        out["rubric"] = q.rubric or []
    if reveal:
        out.update(
            correct=q.correct, accepted_answers=q.accepted_answers, explanation=q.explanation, rubric=q.rubric
        )
    return out


def quiz_out(
    q: Quiz,
    skill_name: str | None = None,
    attempts: list[QuizAttempt] | None = None,
    with_questions: bool = False,
) -> dict[str, Any]:
    attempts = attempts or []
    best = max((a.percent for a in attempts), default=None)
    out: dict[str, Any] = {
        "id": str(q.id),
        "title": q.title,
        "topic": q.topic,
        "skill_id": str(q.skill_id) if q.skill_id else None,
        "skill_name": skill_name,
        "task_id": str(q.task_id) if q.task_id else None,
        "kind": q.kind,
        "difficulty": q.difficulty,
        "source": q.source,
        "ai_provider": q.ai_provider,
        "pass_percent": q.pass_percent,
        "question_count": len(q.questions),
        "attempt_count": len(attempts),
        "best_percent": best,
        "last_attempt_at": iso(max((a.submitted_at for a in attempts), default=None)),
        "created_at": iso(q.created_at),
    }
    if with_questions:
        out["questions"] = [question_out(x) for x in q.questions]
    return out


def attempt_out(a: QuizAttempt) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "quiz_id": str(a.quiz_id),
        "score": a.score,
        "max_score": a.max_score,
        "percent": a.percent,
        "passed": a.passed,
        "results": a.results or [],
        "duration_seconds": a.duration_seconds,
        "submitted_at": iso(a.submitted_at),
    }


def file_out(f: EvidenceFile) -> dict[str, Any]:
    return {
        "id": str(f.id),
        "project_id": str(f.project_id),
        "filename": f.filename,
        "content_type": f.content_type,
        "size_bytes": f.size_bytes,
        "sha256": f.sha256,
        "created_at": iso(f.created_at),
    }


def project_out(
    p: Project, skill_names: dict[str, str], files: list[EvidenceFile] | None = None
) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "title": p.title,
        "description": p.description,
        "repo_url": p.repo_url,
        "repo_verified": False,
        "demo_url": p.demo_url,
        "status": p.status,
        "started_on": iso(p.started_on),
        "completed_on": iso(p.completed_on),
        "skill_ids": p.skill_ids or [],
        "skills": [skill_names[s] for s in (p.skill_ids or []) if s in skill_names],
        "outcomes": p.outcomes,
        "roadmap_task_id": str(p.roadmap_task_id) if p.roadmap_task_id else None,
        "files": [file_out(f) for f in files or []],
        "created_at": iso(p.created_at),
        "updated_at": iso(p.updated_at),
    }
