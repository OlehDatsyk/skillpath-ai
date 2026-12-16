"""Quiz centre: create quizzes (question bank, AI or hand-written), take them, see scores and history."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.ai import tasks as ai_tasks
from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_owned, not_found
from app.models import Quiz, QuizAttempt, QuizQuestion, RoadmapTask, Skill, User
from app.ratelimit import enforce
from app.schemas import attempt_out, question_out, quiz_out
from app.services import quiz as quiz_service
from app.services.catalog import get_skill

router = APIRouter(prefix="/api/quizzes", tags=["quizzes"])


def _skill_names(db: Session, ids: set[Any]) -> dict[Any, str]:
    ids = {i for i in ids if i}
    return dict(db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(ids))).all()) if ids else {}  # type: ignore[arg-type]


@router.get("")
def list_quizzes(
    skill_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    query = (
        select(Quiz)
        .where(Quiz.user_id == user.id)
        .options(selectinload(Quiz.questions))
        .order_by(Quiz.created_at.desc())
    )
    if skill_id:
        query = query.where(Quiz.skill_id == skill_id)
    quizzes = list(db.scalars(query).all())
    attempts: dict[uuid.UUID, list[QuizAttempt]] = {}
    if quizzes:
        for a in db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id.in_([q.id for q in quizzes]))):
            attempts.setdefault(a.quiz_id, []).append(a)
    names = _skill_names(db, {q.skill_id for q in quizzes})
    return [quiz_out(q, names.get(q.skill_id), attempts.get(q.id, [])) for q in quizzes]


class QuestionIn(BaseModel):
    type: Literal["single_choice", "multiple_choice", "short_answer", "practical"]
    prompt: str
    options: list[str] = Field(default_factory=list)
    correct: list[int] = Field(default_factory=list)
    accepted_answers: list[str] = Field(default_factory=list)
    rubric: list[str] = Field(default_factory=list)
    explanation: str = ""


class QuizIn(BaseModel):
    skill_id: uuid.UUID
    topic: str = Field(default="", max_length=200)
    count: int = Field(default=5, ge=1, le=15)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"
    kind: Literal["quiz", "checkpoint"] = "quiz"
    task_id: uuid.UUID | None = None
    source: Literal["bank", "ai", "user"] = "bank"
    questions: list[QuestionIn] = Field(default_factory=list, max_length=15)
    pass_percent: int = Field(default=70, ge=1, le=100)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_quiz(
    body: QuizIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    count = db.scalar(select(func.count()).select_from(Quiz).where(Quiz.user_id == user.id)) or 0
    if count >= get_settings().max_quizzes_per_user:
        raise HTTPException(
            status_code=409,
            detail="You have reached the maximum number of quizzes. Delete some old ones first.",
        )
    skill = get_skill(db, user, body.skill_id)
    if body.task_id is not None:
        get_owned(db, RoadmapTask, body.task_id, user, "Task")
    topic = " ".join(body.topic.split()) or skill.name
    meta: dict[str, Any] = {"source": body.source, "provider": None, "flags": [], "notice": None}
    if body.source == "user":
        questions, rejected = quiz_service.validate_questions([q.model_dump() for q in body.questions])
        if rejected:
            raise HTTPException(status_code=422, detail="; ".join(rejected[:5]))
        if not questions:
            raise HTTPException(status_code=422, detail="Add at least one question.")
    elif body.source == "ai":
        enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
        result = ai_tasks.generate_questions(db, user.id, skill, topic, body.difficulty, body.count)
        questions = result.pop("questions")
        meta = {**meta, **result}
    else:
        questions = quiz_service.bank_questions(skill.slug, body.count, body.difficulty)
    if not questions:
        raise HTTPException(
            status_code=409,
            detail=meta.get("notice")
            or f"SkillPath has no built-in questions for {skill.name} yet. Write your own questions or configure an AI provider.",
        )
    quiz = Quiz(
        user_id=user.id,
        title=f"{'Checkpoint' if body.kind == 'checkpoint' else 'Quiz'}: {topic}"[:200],
        topic=topic,
        skill_id=skill.id,
        task_id=body.task_id,
        kind=body.kind,
        difficulty=body.difficulty,
        source=meta["source"],
        ai_provider=meta.get("provider"),
        pass_percent=body.pass_percent,
    )
    for position, q in enumerate(questions):
        quiz.questions.append(
            QuizQuestion(
                position=position,
                type=q["type"],
                prompt=q["prompt"],
                options=q["options"],
                correct=q["correct"],
                accepted_answers=q["accepted_answers"],
                rubric=q["rubric"],
                explanation=q["explanation"],
            )
        )
    db.add(quiz)
    db.commit()
    out = quiz_out(quiz, skill.name, [], with_questions=True)
    out.update(
        generation={
            "source": meta["source"],
            "provider": meta.get("provider"),
            "flags": meta.get("flags", []),
            "notice": meta.get("notice"),
        }
    )
    return out


@router.get("/attempts")
def all_attempts(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(QuizAttempt, Quiz.title, Quiz.skill_id)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .where(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.submitted_at.desc())
        .limit(limit)
    ).all()
    names = _skill_names(db, {sid for _, _, sid in rows})
    return [
        {
            **{k: v for k, v in attempt_out(a).items() if k != "results"},
            "quiz_title": title,
            "skill_name": names.get(sid),
        }
        for a, title, sid in rows
    ]


def _quiz(db: Session, user: User, quiz_id: uuid.UUID) -> Quiz:
    quiz = db.scalar(
        select(Quiz).where(Quiz.id == quiz_id, Quiz.user_id == user.id).options(selectinload(Quiz.questions))
    )
    if quiz is None:
        raise not_found("Quiz")
    return quiz


@router.get("/{quiz_id}")
def get_quiz(
    quiz_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """The quiz with its questions. Answers are NOT included until an attempt is submitted."""
    quiz = _quiz(db, user, quiz_id)
    attempts = list(
        db.scalars(
            select(QuizAttempt)
            .where(QuizAttempt.quiz_id == quiz.id)
            .order_by(QuizAttempt.submitted_at.desc())
        )
    )
    out = quiz_out(quiz, _skill_names(db, {quiz.skill_id}).get(quiz.skill_id), attempts, with_questions=True)
    out["attempts"] = [{k: v for k, v in attempt_out(a).items() if k != "results"} for a in attempts]
    return out


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quiz(
    quiz_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.delete(_quiz(db, user, quiz_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class AttemptIn(BaseModel):
    answers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    duration_seconds: int | None = Field(default=None, ge=0, le=86_400)


@router.post("/{quiz_id}/attempts", status_code=status.HTTP_201_CREATED)
def submit_attempt(
    quiz_id: uuid.UUID,
    body: AttemptIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    enforce(request, "quiz-attempt", limit=60, window_seconds=600, subject=str(user.id))
    quiz = _quiz(db, user, quiz_id)
    answers = quiz_service.sanitise_answers(body.answers)
    scored = quiz_service.score_attempt(list(quiz.questions), answers, quiz.pass_percent)
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user.id,
        score=scored["score"],
        max_score=scored["max_score"],
        percent=scored["percent"],
        passed=scored["passed"],
        answers=[{"question_id": k, **v} for k, v in answers.items()],
        results=scored["results"],
        duration_seconds=body.duration_seconds,
        submitted_at=datetime.now(UTC),
    )
    db.add(attempt)
    db.commit()
    out = attempt_out(attempt)
    out["graded_questions"] = scored["graded_questions"]
    out["questions"] = [question_out(q, reveal=True) for q in quiz.questions]
    return out


@router.get("/{quiz_id}/attempts/{attempt_id}")
def get_attempt(
    quiz_id: uuid.UUID,
    attempt_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    quiz = _quiz(db, user, quiz_id)
    attempt = db.scalar(
        select(QuizAttempt).where(
            QuizAttempt.id == attempt_id, QuizAttempt.quiz_id == quiz.id, QuizAttempt.user_id == user.id
        )
    )
    if attempt is None:
        raise not_found("Attempt")
    out = attempt_out(attempt)
    out["questions"] = [question_out(q, reveal=True) for q in quiz.questions]
    return out


class FlagIn(BaseModel):
    reason: str = Field(default="", max_length=500)
    flagged: bool = True


@router.post("/{quiz_id}/questions/{question_id}/flag")
def flag_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    body: FlagIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Mark a question as wrong or unclear. Flagged questions are excluded from future scores."""
    quiz = _quiz(db, user, quiz_id)
    question = next((q for q in quiz.questions if q.id == question_id), None)
    if question is None:
        raise not_found("Question")
    question.flagged_at = datetime.now(UTC) if body.flagged else None
    question.flag_reason = body.reason.strip() if body.flagged else ""
    db.commit()
    return question_out(question, reveal=True)
