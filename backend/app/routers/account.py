"""Personal data export (everything SkillPath stores about the learner, as JSON)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import __version__
from app.db import get_db
from app.deps import get_current_user
from app.models import (
    AuditEvent,
    CareerRole,
    EvidenceFile,
    LearnerProfile,
    Project,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    Roadmap,
    RoadmapEvent,
    RoadmapPhase,
    RoadmapTask,
    RoleSkill,
    Skill,
    SkillEvidence,
    SkillHistory,
    StudySession,
    TutorMessage,
    User,
    UserSkill,
)
from app.ratelimit import enforce
from app.schemas import profile_out, user_out

router = APIRouter(prefix="/api/account", tags=["account"])

SKIP = {"password_hash", "token_hash", "data", "user_id", "token_version", "failed_logins", "locked_until"}


def row(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for column in obj.__table__.columns:
        if column.key in SKIP:
            continue
        value = getattr(obj, column.key)
        out[column.key] = (
            value.isoformat()
            if hasattr(value, "isoformat")
            else (str(value) if hasattr(value, "hex") else value)
        )
    return out


def build_export(db: Session, user: User) -> dict[str, Any]:
    uid = user.id

    def rows(model: Any, *where: Any) -> list[dict[str, Any]]:
        return [row(r) for r in db.scalars(select(model).where(*where))]

    quiz_ids = [q.id for q in db.scalars(select(Quiz).where(Quiz.user_id == uid))]
    roadmap_ids = [r.id for r in db.scalars(select(Roadmap).where(Roadmap.user_id == uid))]
    custom_role_ids = [r.id for r in db.scalars(select(CareerRole).where(CareerRole.owner_user_id == uid))]
    return {
        "format": "skillpath-ai-export",
        "app_version": __version__,
        "exported_at": datetime.now(UTC).isoformat(),
        "notes": [
            "Skill levels are self-assessments. Links and evidence were provided by you and were not verified by SkillPath.",
            "Evidence files are listed with their name, size and SHA-256; download each file from your portfolio.",
        ],
        "account": user_out(user).model_dump(),
        "profile": profile_out(db.get(LearnerProfile, uid)),
        "skills": rows(UserSkill, UserSkill.user_id == uid),
        "skill_history": rows(SkillHistory, SkillHistory.user_id == uid),
        "skill_evidence": rows(SkillEvidence, SkillEvidence.user_id == uid),
        "custom_skills": rows(Skill, Skill.owner_user_id == uid),
        "custom_roles": rows(CareerRole, CareerRole.owner_user_id == uid),
        "custom_role_requirements": rows(RoleSkill, RoleSkill.role_id.in_(custom_role_ids))
        if custom_role_ids
        else [],
        "roadmaps": rows(Roadmap, Roadmap.user_id == uid),
        "roadmap_phases": rows(RoadmapPhase, RoadmapPhase.user_id == uid),
        "roadmap_tasks": rows(RoadmapTask, RoadmapTask.user_id == uid),
        "roadmap_events": rows(RoadmapEvent, RoadmapEvent.roadmap_id.in_(roadmap_ids)) if roadmap_ids else [],
        "study_sessions": rows(StudySession, StudySession.user_id == uid),
        "quizzes": rows(Quiz, Quiz.user_id == uid),
        "quiz_questions": rows(QuizQuestion, QuizQuestion.quiz_id.in_(quiz_ids)) if quiz_ids else [],
        "quiz_attempts": rows(QuizAttempt, QuizAttempt.user_id == uid),
        "projects": rows(Project, Project.user_id == uid),
        "evidence_files": rows(EvidenceFile, EvidenceFile.user_id == uid),
        "tutor_messages": rows(TutorMessage, TutorMessage.user_id == uid),
        "security_events": rows(AuditEvent, or_(AuditEvent.user_id == uid)),
    }


@router.get("/export")
def export_data(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    enforce(request, "export", limit=10, window_seconds=3600, subject=str(user.id))
    body = json.dumps(build_export(db, user), ensure_ascii=False, indent=2, default=str)
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content=body,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="skillpath-export-{stamp}.json"',
            "Cache-Control": "no-store",
        },
    )
