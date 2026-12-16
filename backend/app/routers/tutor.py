"""AI tutor: explanations at three levels, coding exercises and answer reviews.

Without an AI key every endpoint still answers, from SkillPath's curated catalogue, and says so.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai import tasks as ai_tasks
from app.db import get_db
from app.deps import get_current_user, not_found
from app.models import LearnerProfile, Quiz, QuizQuestion, Skill, TutorMessage, User
from app.ratelimit import enforce
from app.schemas import iso
from app.services.catalog import get_skill

router = APIRouter(prefix="/api/tutor", tags=["tutor"])

Level = Literal["beginner", "intermediate", "advanced"]


def _level(db: Session, user: User, level: str | None) -> str:
    if level:
        return level
    profile = db.get(LearnerProfile, user.id)
    return profile.explanation_level if profile else "beginner"


def _skill(db: Session, user: User, skill_id: uuid.UUID | None) -> Skill | None:
    return get_skill(db, user, skill_id) if skill_id else None


def _save(
    db: Session, user: User, mode: str, level: str, skill: Skill | None, prompt: str, result: dict[str, Any]
) -> dict[str, Any]:
    message = TutorMessage(
        user_id=user.id,
        mode=mode,
        level=level,
        skill_id=skill.id if skill else None,
        prompt=prompt[:8000],
        response=result,
        source=result["source"],
        ai_provider=result.get("provider"),
    )
    db.add(message)
    db.commit()
    return {
        "id": str(message.id),
        "mode": mode,
        "level": level,
        "skill_name": skill.name if skill else None,
        **result,
        "created_at": iso(message.created_at),
    }


@router.get("/status")
def tutor_status(_: User = Depends(get_current_user)) -> dict[str, Any]:
    return ai_tasks.ai_status()


class ExplainIn(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    level: Level | None = None
    skill_id: uuid.UUID | None = None


@router.post("/explain")
def explain(
    body: ExplainIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
    level, skill = _level(db, user, body.level), _skill(db, user, body.skill_id)
    result = ai_tasks.explain(db, user.id, body.question.strip(), level, skill)
    return _save(db, user, "explain", level, skill, body.question, result)


class ExerciseIn(BaseModel):
    skill_id: uuid.UUID | None = None
    topic: str = Field(default="", max_length=500)
    level: Level | None = None
    language: str = Field(default="", max_length=30)


@router.post("/exercise")
def exercise(
    body: ExerciseIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
    level, skill = _level(db, user, body.level), _skill(db, user, body.skill_id)
    result = ai_tasks.exercise(db, user.id, skill, body.topic.strip(), level, body.language.strip().lower())
    return _save(
        db, user, "exercise", level, skill, body.topic or (skill.name if skill else "exercise"), result
    )


class ReviewIn(BaseModel):
    question: str = Field(default="", max_length=4000)
    answer: str = Field(min_length=1, max_length=8000)
    level: Level | None = None
    skill_id: uuid.UUID | None = None
    rubric: list[str] = Field(default_factory=list, max_length=8)
    quiz_question_id: uuid.UUID | None = None


@router.post("/review")
def review(
    body: ReviewIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
    level, skill = _level(db, user, body.level), _skill(db, user, body.skill_id)
    question, rubric = body.question, [r[:300] for r in body.rubric]
    if body.quiz_question_id:
        row = db.execute(
            select(QuizQuestion, Quiz.skill_id)
            .join(Quiz, Quiz.id == QuizQuestion.quiz_id)
            .where(QuizQuestion.id == body.quiz_question_id, Quiz.user_id == user.id)
        ).first()
        if row is None:
            raise not_found("Question")
        q, quiz_skill = row
        question, rubric = q.prompt, list(q.rubric or [])
        if skill is None and quiz_skill:
            skill = db.get(Skill, quiz_skill)
    if not question.strip():
        question = "(no question given)"
    result = ai_tasks.review(db, user.id, question, body.answer, level, rubric, skill)
    result["data"]["rubric"] = rubric
    return _save(db, user, "review", level, skill, f"{question}\n---\n{body.answer}", result)


@router.get("/history")
def history(
    limit: int = Query(default=30, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(TutorMessage, Skill.name)
        .outerjoin(Skill, Skill.id == TutorMessage.skill_id)
        .where(TutorMessage.user_id == user.id)
        .order_by(TutorMessage.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(m.id),
            "mode": m.mode,
            "level": m.level,
            "skill_name": name,
            "prompt": m.prompt,
            **m.response,
            "created_at": iso(m.created_at),
        }
        for m, name in rows
    ]


@router.delete("/history/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(
    message_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    message = db.scalar(
        select(TutorMessage).where(TutorMessage.id == message_id, TutorMessage.user_id == user.id)
    )
    if message is None:
        raise not_found("Message")
    db.delete(message)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    db.execute(delete(TutorMessage).where(TutorMessage.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
