"""Progress analytics, study-time log and the personal dashboard.

Every number here is computed from the learner's own recorded activity (study sessions, completed tasks, quiz
attempts, skill-history entries). Nothing is estimated, sampled or invented; empty data gives empty charts.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_owned
from app.models import (
    LEVELS,
    CareerRole,
    LearnerProfile,
    Quiz,
    QuizAttempt,
    Roadmap,
    RoadmapTask,
    Skill,
    SkillHistory,
    StudySession,
    User,
    UserSkill,
)
from app.schemas import iso, roadmap_summary, task_out
from app.services import gap as gap_service
from app.services.catalog import get_skill

router = APIRouter(prefix="/api", tags=["progress"])


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _today() -> date:
    return datetime.now(UTC).date()


def activity_days(db: Session, user_id: uuid.UUID, since: date) -> dict[date, dict[str, int]]:
    """Per-day study minutes, completed tasks and quiz attempts since ``since`` (inclusive)."""
    days: dict[date, dict[str, int]] = defaultdict(lambda: {"minutes": 0, "tasks": 0, "quizzes": 0})
    for day, minutes in db.execute(
        select(StudySession.studied_on, func.sum(StudySession.minutes))
        .where(StudySession.user_id == user_id, StudySession.studied_on >= since)
        .group_by(StudySession.studied_on)
    ):
        days[day]["minutes"] += int(minutes or 0)
    for (completed_at,) in db.execute(
        select(RoadmapTask.completed_at).where(
            RoadmapTask.user_id == user_id,
            RoadmapTask.status == "done",
            RoadmapTask.completed_at.is_not(None),
            RoadmapTask.archived_at.is_(None),
        )
    ):
        d = completed_at.astimezone(UTC).date()
        if d >= since:
            days[d]["tasks"] += 1
    for (submitted_at,) in db.execute(select(QuizAttempt.submitted_at).where(QuizAttempt.user_id == user_id)):
        d = submitted_at.astimezone(UTC).date()
        if d >= since:
            days[d]["quizzes"] += 1
    return days


def streaks(active: set[date], today: date) -> tuple[int, int]:
    """(current streak, longest streak) in days. The current streak may end today or yesterday."""
    current = 0
    cursor = today if today in active else today - timedelta(days=1)
    while cursor in active:
        current += 1
        cursor -= timedelta(days=1)
    longest = run = 0
    previous: date | None = None
    for d in sorted(active):
        run = run + 1 if previous and d - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = d
    return current, longest


@router.get("/analytics")
def analytics(
    weeks: int = Query(default=12, ge=1, le=104),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    today = _today()
    first_week = monday(today) - timedelta(weeks=weeks - 1)
    profile = db.get(LearnerProfile, user.id)
    goal_minutes = int((profile.weekly_hours if profile else 5) * 60)
    days = activity_days(db, user.id, min(first_week, today - timedelta(days=89)))

    weekly: list[dict[str, Any]] = []
    for i in range(weeks):
        start = first_week + timedelta(weeks=i)
        span = [
            days.get(start + timedelta(days=k), {"minutes": 0, "tasks": 0, "quizzes": 0}) for k in range(7)
        ]
        minutes = sum(d["minutes"] for d in span)
        weekly.append(
            {
                "week_start": start.isoformat(),
                "minutes": minutes,
                "tasks_completed": sum(d["tasks"] for d in span),
                "quiz_attempts": sum(d["quizzes"] for d in span),
                "goal_minutes": goal_minutes,
                "met_goal": minutes >= goal_minutes,
            }
        )

    attempts = db.execute(
        select(QuizAttempt, Quiz.title, Skill.name)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .outerjoin(Skill, Skill.id == Quiz.skill_id)
        .where(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.submitted_at)
    ).all()
    quiz_series = [
        {
            "submitted_at": iso(a.submitted_at),
            "percent": a.percent,
            "passed": a.passed,
            "quiz_title": title,
            "skill_name": name,
        }
        for a, title, name in attempts
    ]
    for w in weekly:
        start = date.fromisoformat(w["week_start"])
        scores = [
            a.percent
            for a, _, _ in attempts
            if start <= a.submitted_at.astimezone(UTC).date() < start + timedelta(days=7)
        ]
        w["average_quiz_percent"] = round(sum(scores) / len(scores), 1) if scores else None

    history = db.execute(
        select(SkillHistory, Skill.name)
        .join(Skill, Skill.id == SkillHistory.skill_id)
        .where(SkillHistory.user_id == user.id)
        .order_by(SkillHistory.created_at)
    ).all()
    timeline: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for h, name in history:
        timeline[name].append({"at": iso(h.created_at), "level": h.new_level, "source": h.source})
    since_dt = datetime.combine(first_week, datetime.min.time(), tzinfo=UTC)
    improved = {
        h.skill_id
        for h, _ in history
        if h.created_at >= since_dt and h.old_level is not None and h.new_level > h.old_level
    }
    current = db.execute(
        select(UserSkill.level, func.count()).where(UserSkill.user_id == user.id).group_by(UserSkill.level)
    ).all()
    level_counts = {LEVELS[lvl]: int(c) for lvl, c in current}

    by_skill = db.execute(
        select(Skill.name, func.sum(StudySession.minutes))
        .join(Skill, Skill.id == StudySession.skill_id)
        .where(StudySession.user_id == user.id, StudySession.studied_on >= first_week)
        .group_by(Skill.name)
        .order_by(func.sum(StudySession.minutes).desc())
        .limit(10)
    ).all()

    roadmaps = list(
        db.scalars(select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status != "archived"))
    )
    roadmap_rows = []
    for r in roadmaps:
        total, done = db.execute(
            select(func.count(), func.count().filter(RoadmapTask.status == "done")).where(
                RoadmapTask.roadmap_id == r.id, RoadmapTask.archived_at.is_(None)
            )
        ).one()
        roadmap_rows.append(
            {
                "id": str(r.id),
                "title": r.title,
                "status": r.status,
                "total": int(total),
                "done": int(done),
                "percent": round(100 * done / total, 1) if total else 0.0,
            }
        )

    active = {d for d, v in days.items() if v["minutes"] or v["tasks"] or v["quizzes"]}
    current_streak, longest_streak = streaks(active, today)
    last28 = {today - timedelta(days=k) for k in range(28)}
    daily = [
        {
            "date": (today - timedelta(days=k)).isoformat(),
            **days.get(today - timedelta(days=k), {"minutes": 0, "tasks": 0, "quizzes": 0}),
        }
        for k in range(83, -1, -1)
    ]
    window_minutes = sum(w["minutes"] for w in weekly)
    total_minutes = (
        db.scalar(
            select(func.coalesce(func.sum(StudySession.minutes), 0)).where(StudySession.user_id == user.id)
        )
        or 0
    )
    total_tasks = (
        db.scalar(
            select(func.count())
            .select_from(RoadmapTask)
            .where(
                RoadmapTask.user_id == user.id,
                RoadmapTask.status == "done",
                RoadmapTask.archived_at.is_(None),
            )
        )
        or 0
    )
    return {
        "weeks": weeks,
        "totals": {
            "study_minutes_all_time": int(total_minutes),
            "study_minutes_window": window_minutes,
            "tasks_completed_all_time": int(total_tasks),
            "tasks_completed_window": sum(w["tasks_completed"] for w in weekly),
            "quiz_attempts": len(attempts),
            "average_quiz_percent": round(sum(a.percent for a, _, _ in attempts) / len(attempts), 1)
            if attempts
            else None,
            "skills_improved_window": len(improved),
        },
        "consistency": {
            "active_days_last_28": len(active & last28),
            "current_streak_days": current_streak,
            "longest_streak_days": longest_streak,
            "weeks_meeting_goal": sum(1 for w in weekly if w["met_goal"]),
            "weekly_goal_minutes": goal_minutes,
        },
        "weekly": weekly,
        "daily": daily,
        "quiz_scores": quiz_series[-100:],
        "skill_timeline": [{"skill": name, "points": points} for name, points in sorted(timeline.items())],
        "level_distribution": level_counts,
        "study_by_skill": [{"skill": name, "minutes": int(m or 0)} for name, m in by_skill],
        "roadmaps": roadmap_rows,
        "method": "All figures come from your own records: logged study sessions (including time logged when completing tasks), completed roadmap tasks, quiz attempts and skill-profile changes.",
    }


# --------------------------------------------------------------------------- study sessions


class SessionIn(BaseModel):
    minutes: int = Field(ge=1, le=960)
    studied_on: date | None = None
    skill_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    note: str = Field(default="", max_length=500)


@router.get("/study-sessions")
def list_sessions(
    limit: int = Query(default=50, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(StudySession, Skill.name)
        .outerjoin(Skill, Skill.id == StudySession.skill_id)
        .where(StudySession.user_id == user.id)
        .order_by(StudySession.studied_on.desc(), StudySession.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(s.id),
            "minutes": s.minutes,
            "studied_on": iso(s.studied_on),
            "skill_id": str(s.skill_id) if s.skill_id else None,
            "skill_name": name,
            "task_id": str(s.task_id) if s.task_id else None,
            "note": s.note,
            "created_at": iso(s.created_at),
        }
        for s, name in rows
    ]


@router.post("/study-sessions", status_code=status.HTTP_201_CREATED)
def log_session(
    body: SessionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    studied_on = body.studied_on or _today()
    if studied_on > _today() + timedelta(days=1) or studied_on < _today() - timedelta(days=366):
        raise HTTPException(
            status_code=422, detail="The date must be within the last year and not in the future."
        )
    day_total = (
        db.scalar(
            select(func.coalesce(func.sum(StudySession.minutes), 0)).where(
                StudySession.user_id == user.id, StudySession.studied_on == studied_on
            )
        )
        or 0
    )
    if day_total + body.minutes > 24 * 60:
        raise HTTPException(status_code=422, detail="That would be more than 24 hours of study on one day.")
    skill_id = get_skill(db, user, body.skill_id).id if body.skill_id else None
    task = get_owned(db, RoadmapTask, body.task_id, user, "Task") if body.task_id else None
    session = StudySession(
        user_id=user.id,
        minutes=body.minutes,
        studied_on=studied_on,
        skill_id=skill_id or (task.skill_id if task else None),
        task_id=task.id if task else None,
        note=body.note.strip(),
    )
    db.add(session)
    db.commit()
    return {"id": str(session.id), "minutes": session.minutes, "studied_on": iso(session.studied_on)}


@router.delete("/study-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.delete(get_owned(db, StudySession, session_id, user, "Study session"))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- dashboard


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    today = _today()
    profile = db.get(LearnerProfile, user.id)
    role = db.get(CareerRole, profile.target_role_id) if profile and profile.target_role_id else None
    gap = None
    if role is not None and (role.owner_user_id is None or role.owner_user_id == user.id):
        result = gap_service.analyse(db, user.id, role)
        gap = {
            k: result[k]
            for k in (
                "role",
                "readiness_percent",
                "evidence_backed_percent",
                "core_counts",
                "estimated_hours_core",
            )
        }
        gap["top_priorities"] = result["priorities"][:3]
    active = list(
        db.scalars(
            select(Roadmap)
            .where(Roadmap.user_id == user.id, Roadmap.status.in_(("active", "paused")))
            .order_by(Roadmap.updated_at.desc())
        )
    )
    roadmap_cards = []
    for r in active[:3]:
        total, done = db.execute(
            select(func.count(), func.count().filter(RoadmapTask.status == "done")).where(
                RoadmapTask.roadmap_id == r.id, RoadmapTask.archived_at.is_(None)
            )
        ).one()
        roadmap_cards.append(roadmap_summary(r, int(total), int(done)))
    next_tasks: list[dict[str, Any]] = []
    running = [r for r in active if r.status == "active"]
    if running:
        rows = db.scalars(
            select(RoadmapTask)
            .where(
                RoadmapTask.roadmap_id.in_([r.id for r in running]),
                RoadmapTask.archived_at.is_(None),
                RoadmapTask.status.in_(("todo", "in_progress")),
            )
            .order_by(
                RoadmapTask.status != "in_progress",
                RoadmapTask.due_date,
                RoadmapTask.week,
                RoadmapTask.position,
            )
            .limit(6)
        ).all()
        titles = {r.id: r.title for r in running}
        next_tasks = [
            {
                **task_out(t),
                "roadmap_id": str(t.roadmap_id),
                "roadmap_title": titles.get(t.roadmap_id),
                "overdue": bool(t.due_date and t.due_date < today),
            }
            for t in rows
        ]
    week_start = monday(today)
    days = activity_days(db, user.id, today - timedelta(days=60))
    week_minutes = sum(v["minutes"] for d, v in days.items() if d >= week_start)
    current_streak, _ = streaks(
        {d for d, v in days.items() if v["minutes"] or v["tasks"] or v["quizzes"]}, today
    )
    recent = db.execute(
        select(QuizAttempt, Quiz.title)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .where(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.submitted_at.desc())
        .limit(3)
    ).all()
    skill_count = (
        db.scalar(select(func.count()).select_from(UserSkill).where(UserSkill.user_id == user.id)) or 0
    )
    return {
        "onboarding_completed": bool(profile and profile.onboarding_completed_at),
        "target_role": {"id": str(role.id), "title": role.title} if role else None,
        "gap": gap,
        "roadmaps": roadmap_cards,
        "next_tasks": next_tasks,
        "this_week": {
            "minutes": week_minutes,
            "goal_minutes": int((profile.weekly_hours if profile else 5) * 60),
            "week_start": week_start.isoformat(),
        },
        "streak_days": current_streak,
        "recent_quizzes": [
            {
                "quiz_id": str(a.quiz_id),
                "attempt_id": str(a.id),
                "title": t,
                "percent": a.percent,
                "passed": a.passed,
                "submitted_at": iso(a.submitted_at),
            }
            for a, t in recent
        ],
        "skill_count": int(skill_count),
    }
