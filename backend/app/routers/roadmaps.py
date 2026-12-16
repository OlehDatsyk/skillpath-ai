"""Learning roadmaps: generation, editing, reordering, completion, pausing, target dates and regeneration."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import tasks as ai_tasks
from app.ai.providers import AIError
from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_owned, not_found
from app.models import (
    CareerRole,
    LearnerProfile,
    Roadmap,
    RoadmapEvent,
    RoadmapPhase,
    RoadmapTask,
    Skill,
    StudySession,
    User,
)
from app.ratelimit import enforce
from app.schemas import iso, phase_out, roadmap_summary, task_out
from app.services import gap as gap_service
from app.services import roadmap as rm
from app.services.catalog import get_role, get_skill

router = APIRouter(prefix="/api/roadmaps", tags=["roadmaps"])


# --------------------------------------------------------------------------- helpers


def _load(
    db: Session, user: User, roadmap_id: uuid.UUID, *, lock: bool = False, writable: bool = False
) -> Roadmap:
    roadmap = get_owned(db, Roadmap, roadmap_id, user, "Roadmap", lock=lock)
    if writable and roadmap.status == "archived":
        raise HTTPException(
            status_code=409, detail="This roadmap is archived. Restore it before changing it."
        )
    return roadmap


def _skill_names(db: Session, ids: set[Any]) -> dict[Any, str]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(ids))).all())  # type: ignore[arg-type]


def _counts(db: Session, roadmap_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    rows = db.execute(
        select(RoadmapTask.roadmap_id, func.count(), func.count().filter(RoadmapTask.status == "done"))
        .where(RoadmapTask.roadmap_id.in_(roadmap_ids), RoadmapTask.archived_at.is_(None))
        .group_by(RoadmapTask.roadmap_id)
    ).all()
    return {rid: (int(total), int(done)) for rid, total, done in rows}


def current_feasibility(roadmap: Roadmap, tasks: list[RoadmapTask]) -> dict[str, Any]:
    open_tasks = [t for t in tasks if t.archived_at is None and t.status not in ("done", "skipped")]
    remaining = sum(t.estimated_minutes for t in open_tasks)
    weeks = max((t.week for t in open_tasks), default=0)
    return rm.feasibility(roadmap, remaining, weeks)


def detail(db: Session, roadmap: Roadmap) -> dict[str, Any]:
    phases = list(
        db.scalars(
            select(RoadmapPhase).where(RoadmapPhase.roadmap_id == roadmap.id).order_by(RoadmapPhase.position)
        )
    )
    tasks = rm.ordered_tasks(db, roadmap, include_archived=True)
    names = _skill_names(
        db, {t.skill_id for t in tasks} | {uuid.UUID(s) for p in phases for s in p.skill_ids}
    )
    serialised = [task_out(t, names) for t in tasks]
    open_tasks = [t for t in serialised if not t["archived_at"]]
    done = [t for t in open_tasks if t["status"] == "done"]
    role = db.get(CareerRole, roadmap.role_id) if roadmap.role_id else None
    weeks: dict[int, dict[str, int]] = {}
    for t in open_tasks:
        w = weeks.setdefault(t["week"], {"week": t["week"], "tasks": 0, "done": 0, "minutes": 0})
        w["tasks"] += 1
        w["done"] += t["status"] == "done"
        w["minutes"] += t["estimated_minutes"]
    out = roadmap_summary(roadmap, len(open_tasks), len(done), role.title if role else None)
    out.update(
        phases=[
            {
                **phase_out(p, [t for t in serialised if t["phase_id"] == str(p.id)]),
                "skill_names": [names.get(uuid.UUID(s), "") for s in p.skill_ids],
            }
            for p in phases
        ],
        archived_tasks=[t for t in serialised if t["archived_at"]],
        weeks=[weeks[k] for k in sorted(weeks)],
        feasibility=current_feasibility(roadmap, tasks),
        estimated_minutes_total=sum(t["estimated_minutes"] for t in open_tasks),
        completed_minutes=sum(t["actual_minutes"] or t["estimated_minutes"] for t in done),
    )
    return out


def _after_change(db: Session, roadmap: Roadmap) -> dict[str, Any]:
    db.flush()
    info = rm.schedule(db, roadmap)
    roadmap.plan_notes = rm.feasibility_notes(info)
    rm.refresh_status(roadmap, rm.ordered_tasks(db, roadmap))
    roadmap.updated_at = datetime.now(UTC)
    return info


def _task_limit(db: Session, roadmap: Roadmap, adding: int = 1) -> None:
    count = (
        db.scalar(select(func.count()).select_from(RoadmapTask).where(RoadmapTask.roadmap_id == roadmap.id))
        or 0
    )
    if count + adding > get_settings().max_tasks_per_roadmap:
        raise HTTPException(status_code=409, detail="This roadmap has reached the maximum number of tasks.")


# --------------------------------------------------------------------------- roadmaps


@router.get("")
def list_roadmaps(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Roadmap, CareerRole.title)
        .outerjoin(CareerRole, CareerRole.id == Roadmap.role_id)
        .where(Roadmap.user_id == user.id)
        .order_by(Roadmap.status == "archived", Roadmap.created_at.desc())
    ).all()
    counts = _counts(db, [r.id for r, _ in rows])
    return [roadmap_summary(r, *counts.get(r.id, (0, 0)), role_title=title) for r, title in rows]


class RoadmapIn(BaseModel):
    role_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    target_date: date | None = None
    weekly_hours: float | None = Field(default=None, ge=0.5, le=60)
    include_optional: bool = True
    use_ai: bool = False


@router.post("", status_code=status.HTTP_201_CREATED)
def create_roadmap(
    body: RoadmapIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    enforce(request, "roadmap-create", limit=20, window_seconds=3600, subject=str(user.id))
    count = db.scalar(select(func.count()).select_from(Roadmap).where(Roadmap.user_id == user.id)) or 0
    if count >= get_settings().max_roadmaps_per_user:
        raise HTTPException(
            status_code=409,
            detail="You have reached the maximum number of roadmaps. Delete or archive an old one first.",
        )
    profile = db.get(LearnerProfile, user.id)
    role_id = body.role_id or (profile.target_role_id if profile else None)
    if role_id is None:
        raise HTTPException(
            status_code=422, detail="Choose a target role first (career explorer), or pass role_id."
        )
    role = get_role(db, user, role_id)
    today = datetime.now(UTC).date()
    start = body.start_date or today
    if start < today - timedelta(days=365):
        raise HTTPException(status_code=422, detail="The start date is too far in the past.")
    target = body.target_date or rm.default_target(profile, start)
    if target <= start:
        raise HTTPException(status_code=422, detail="The target date must be after the start date.")
    weekly = body.weekly_hours or (profile.weekly_hours if profile else 5.0)
    gap = gap_service.analyse(db, user.id, role)
    skills = {
        s.id: s
        for s in db.scalars(
            select(Skill).where(Skill.id.in_([uuid.UUID(i["skill_id"]) for i in gap["items"]]))
        )
    }
    phases = rm.plan_phases(gap, skills, role, profile, body.include_optional)
    if not phases:
        raise HTTPException(
            status_code=409,
            detail="Your skill profile already meets every requirement of this role with evidence, so there is nothing to plan. Try a different role or raise your goals.",
        )
    source, provider, notes = "rules", None, []
    if body.use_ai:
        enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
        by_id = {i["skill_id"]: i for i in gap["items"]}
        formats, _ = rm.learner_prefs(profile)
        level = profile.explanation_level if profile else "beginner"
        ai_used = False
        for phase in phases:
            try:
                specs, meta = ai_tasks.plan_phase_tasks(
                    db, user.id, [skills[s] for s in phase.skill_ids], by_id, weekly, formats, level
                )
            except (AIError, ai_tasks.QuotaExceeded) as exc:
                notes.append(ai_tasks._ai_failure(exc))
                break
            phase.tasks = specs
            ai_used, provider = True, meta["provider"]
        if ai_used:
            source = "ai"
    total_tasks = sum(len(p.tasks) for p in phases)
    if total_tasks > get_settings().max_tasks_per_roadmap:
        raise HTTPException(
            status_code=409,
            detail="The generated roadmap would be too large. Leave optional skills out or choose a narrower role.",
        )
    roadmap, _ = rm.create_roadmap(
        db,
        user_id=user.id,
        role=role,
        gap=gap,
        phases=phases,
        title=body.title or f"Path to {role.title}",
        start_date=start,
        target_date=target,
        weekly_hours=weekly,
        source=source,
        ai_provider=provider,
    )
    roadmap.plan_notes = list(roadmap.plan_notes) + notes[:1]
    db.commit()
    return detail(db, roadmap)


@router.get("/{roadmap_id}")
def get_roadmap(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return detail(db, _load(db, user, roadmap_id))


class RoadmapPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    weekly_hours: float | None = Field(default=None, ge=0.5, le=60)


@router.patch("/{roadmap_id}")
def update_roadmap(
    roadmap_id: uuid.UUID,
    body: RoadmapPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    if body.title is not None:
        roadmap.title = body.title.strip()
    if body.weekly_hours is not None and body.weekly_hours != roadmap.weekly_hours:
        old = roadmap.weekly_hours
        roadmap.weekly_hours = body.weekly_hours
        _after_change(db, roadmap)
        rm.log_event(
            db,
            roadmap,
            "weekly_hours",
            f"Weekly study time changed from {old:g} h to {body.weekly_hours:g} h; open tasks rescheduled.",
        )
    db.commit()
    return detail(db, roadmap)


class TargetIn(BaseModel):
    target_date: date
    adjust_weekly_hours: bool = False


@router.post("/{roadmap_id}/target-date")
def change_target(
    roadmap_id: uuid.UUID,
    body: TargetIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    today = datetime.now(UTC).date()
    if body.target_date <= max(today, roadmap.start_date):
        raise HTTPException(
            status_code=422, detail="The target date must be in the future and after the start date."
        )
    old = roadmap.target_date
    roadmap.target_date = body.target_date
    info = _after_change(db, roadmap)
    message = f"Target date changed from {old.isoformat()} to {body.target_date.isoformat()}."
    if body.adjust_weekly_hours and not info["on_track"] and info["weekly_hours_needed_for_target"]:
        roadmap.weekly_hours = min(60.0, float(info["weekly_hours_needed_for_target"]))
        _after_change(db, roadmap)
        message += f" Weekly study time raised to {roadmap.weekly_hours:g} h to fit."
    rm.log_event(db, roadmap, "target_date", message, old=old.isoformat(), new=body.target_date.isoformat())
    db.commit()
    return detail(db, roadmap)


@router.post("/{roadmap_id}/pause")
def pause_roadmap(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    if roadmap.status != "active":
        raise HTTPException(status_code=409, detail="Only an active roadmap can be paused.")
    rm.pause(db, roadmap)
    db.commit()
    return detail(db, roadmap)


@router.post("/{roadmap_id}/resume")
def resume_roadmap(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    if roadmap.status != "paused":
        raise HTTPException(status_code=409, detail="This roadmap is not paused.")
    rm.resume(db, roadmap)
    rm.refresh_status(roadmap, rm.ordered_tasks(db, roadmap))
    db.commit()
    return detail(db, roadmap)


@router.post("/{roadmap_id}/archive")
def archive_roadmap(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True)
    roadmap.status = "archived"
    rm.log_event(db, roadmap, "archived", "Roadmap archived (all progress kept).")
    db.commit()
    return detail(db, roadmap)


@router.post("/{roadmap_id}/restore")
def restore_roadmap(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True)
    if roadmap.status != "archived":
        raise HTTPException(status_code=409, detail="This roadmap is not archived.")
    roadmap.status = "active"
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "restored", "Roadmap restored from the archive.")
    db.commit()
    return detail(db, roadmap)


@router.delete("/{roadmap_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_roadmap(
    roadmap_id: uuid.UUID,
    confirm: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a roadmap. Refused without confirm=true when it contains completed tasks. Logged study time is kept."""
    roadmap = _load(db, user, roadmap_id, lock=True)
    done = (
        db.scalar(
            select(func.count())
            .select_from(RoadmapTask)
            .where(RoadmapTask.roadmap_id == roadmap.id, RoadmapTask.status == "done")
        )
        or 0
    )
    if done and not confirm:
        raise HTTPException(
            status_code=409,
            detail=f"This roadmap has {done} completed task(s). Archive it to keep them, or confirm deletion. Your logged study time is kept either way.",
        )
    db.delete(roadmap)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{roadmap_id}/events")
def roadmap_events(
    roadmap_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    roadmap = _load(db, user, roadmap_id)
    rows = db.scalars(
        select(RoadmapEvent)
        .where(RoadmapEvent.roadmap_id == roadmap.id)
        .order_by(RoadmapEvent.created_at.desc())
        .limit(200)
    )
    return [
        {
            "id": str(e.id),
            "kind": e.kind,
            "summary": e.summary,
            "details": e.details,
            "created_at": iso(e.created_at),
        }
        for e in rows
    ]


# --------------------------------------------------------------------------- phases and tasks


def _phase(db: Session, roadmap: Roadmap, phase_id: uuid.UUID) -> RoadmapPhase:
    phase = db.scalar(
        select(RoadmapPhase).where(RoadmapPhase.id == phase_id, RoadmapPhase.roadmap_id == roadmap.id)
    )
    if phase is None:
        raise not_found("Phase")
    return phase


def _task(db: Session, roadmap: Roadmap, task_id: uuid.UUID) -> RoadmapTask:
    task = db.scalar(
        select(RoadmapTask).where(RoadmapTask.id == task_id, RoadmapTask.roadmap_id == roadmap.id)
    )
    if task is None:
        raise not_found("Task")
    return task


class PhasePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


@router.patch("/{roadmap_id}/phases/{phase_id}")
def update_phase(
    roadmap_id: uuid.UUID,
    phase_id: uuid.UUID,
    body: PhasePatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    phase = _phase(db, roadmap, phase_id)
    if body.title is not None:
        phase.title = body.title.strip()
    if body.description is not None:
        phase.description = body.description.strip()
    db.commit()
    return detail(db, roadmap)


class OrderIn(BaseModel):
    task_ids: list[uuid.UUID] = Field(max_length=600)


@router.put("/{roadmap_id}/phases/{phase_id}/order")
def reorder(
    roadmap_id: uuid.UUID,
    phase_id: uuid.UUID,
    body: OrderIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    phase = _phase(db, roadmap, phase_id)
    tasks = {
        t.id: t
        for t in db.scalars(
            select(RoadmapTask).where(RoadmapTask.phase_id == phase.id, RoadmapTask.archived_at.is_(None))
        )
    }
    if len(body.task_ids) != len(set(body.task_ids)) or set(body.task_ids) != set(tasks):
        raise HTTPException(
            status_code=422, detail="Send every task of the phase exactly once, in the new order."
        )
    for position, task_id in enumerate(body.task_ids):
        tasks[task_id].position = position
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "reordered", f"Tasks reordered in “{phase.title}”.")
    db.commit()
    return detail(db, roadmap)


Kind = Literal["topic", "exercise", "mini_project", "revision", "checkpoint"]


class TaskIn(BaseModel):
    phase_id: uuid.UUID
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    kind: Kind = "topic"
    estimated_minutes: int = Field(default=60, ge=5, le=1200)
    skill_id: uuid.UUID | None = None
    position: int | None = Field(default=None, ge=0)


def _place(db: Session, phase: RoadmapPhase, task: RoadmapTask, position: int | None) -> None:
    siblings = list(
        db.scalars(
            select(RoadmapTask)
            .where(
                RoadmapTask.phase_id == phase.id, RoadmapTask.archived_at.is_(None), RoadmapTask.id != task.id
            )
            .order_by(RoadmapTask.position, RoadmapTask.created_at)
        )
    )
    index = len(siblings) if position is None else min(position, len(siblings))
    siblings.insert(index, task)
    for i, t in enumerate(siblings):
        t.position = i


@router.post("/{roadmap_id}/tasks", status_code=status.HTTP_201_CREATED)
def add_task(
    roadmap_id: uuid.UUID, body: TaskIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    _task_limit(db, roadmap)
    phase = _phase(db, roadmap, body.phase_id)
    skill_id = get_skill(db, user, body.skill_id).id if body.skill_id else None
    task = RoadmapTask(
        roadmap_id=roadmap.id,
        phase_id=phase.id,
        user_id=user.id,
        kind=body.kind,
        title=body.title.strip(),
        description=body.description.strip(),
        estimated_minutes=body.estimated_minutes,
        skill_id=skill_id,
        origin="user",
        dedupe_key=f"user:{uuid.uuid4().hex}",
    )
    db.add(task)
    db.flush()
    _place(db, phase, task, body.position)
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "task_added", f"Task added: {task.title}")
    db.commit()
    return detail(db, roadmap)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    kind: Kind | None = None
    estimated_minutes: int | None = Field(default=None, ge=5, le=1200)
    skill_id: uuid.UUID | None = None
    clear_skill: bool = False
    phase_id: uuid.UUID | None = None
    position: int | None = Field(default=None, ge=0)


@router.patch("/{roadmap_id}/tasks/{task_id}")
def edit_task(
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    body: TaskPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    task = _task(db, roadmap, task_id)
    if task.archived_at is not None:
        raise HTTPException(status_code=409, detail="Restore this task before editing it.")
    changed = False
    for field in ("title", "description", "kind", "estimated_minutes"):
        value = getattr(body, field)
        if value is not None and value != getattr(task, field):
            setattr(task, field, value.strip() if isinstance(value, str) else value)
            changed = True
    if body.clear_skill:
        task.skill_id, changed = None, True
    elif body.skill_id is not None:
        task.skill_id, changed = get_skill(db, user, body.skill_id).id, True
    if body.phase_id is not None or body.position is not None:
        phase = _phase(db, roadmap, body.phase_id or task.phase_id)
        task.phase_id = phase.id
        db.flush()
        _place(db, phase, task, body.position)
    if changed:
        task.edited_by_user = True
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "task_edited", f"Task edited: {task.title}")
    db.commit()
    return detail(db, roadmap)


class StatusIn(BaseModel):
    status: Literal["todo", "in_progress", "done", "skipped"]
    actual_minutes: int | None = Field(default=None, ge=1, le=1200)
    log_study_time: bool = True
    note: str = Field(default="", max_length=500)


@router.post("/{roadmap_id}/tasks/{task_id}/status")
def set_status(
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    body: StatusIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Mark a task done, in progress, skipped, or back to to-do. Logged study time is never removed by reopening."""
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    task = _task(db, roadmap, task_id)
    if task.archived_at is not None:
        raise HTTPException(status_code=409, detail="Restore this task before changing its status.")
    previous = task.status
    task.status = body.status
    if body.status == "done" and previous != "done":
        task.completed_at = datetime.now(UTC)
        task.actual_minutes = body.actual_minutes or task.estimated_minutes
        if body.log_study_time:
            db.add(
                StudySession(
                    user_id=user.id,
                    task_id=task.id,
                    skill_id=task.skill_id,
                    minutes=task.actual_minutes,
                    studied_on=datetime.now(UTC).date(),
                    note=body.note.strip() or f"Completed: {task.title}"[:500],
                )
            )
    elif body.status != "done":
        task.completed_at = None
        if previous == "done":
            task.actual_minutes = None
    _after_change(db, roadmap)
    if previous != body.status:
        rm.log_event(db, roadmap, f"task_{body.status}", f"“{task.title}”: {previous} → {body.status}")
    db.commit()
    return detail(db, roadmap)


@router.delete("/{roadmap_id}/tasks/{task_id}")
def remove_task(
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    confirm_completed: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Archive a task (never a hard delete). Completed tasks need confirm_completed=true."""
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    task = _task(db, roadmap, task_id)
    if task.status == "done" and not confirm_completed:
        raise HTTPException(
            status_code=409,
            detail="This task is completed. Confirm to archive it; it stays in the archive and your study time is kept.",
        )
    task.archived_at = datetime.now(UTC)
    task.archive_reason = "removed"
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "task_archived", f"Task archived: {task.title}")
    db.commit()
    return detail(db, roadmap)


@router.post("/{roadmap_id}/tasks/{task_id}/restore")
def restore_task(
    roadmap_id: uuid.UUID,
    task_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    task = _task(db, roadmap, task_id)
    if task.archived_at is None:
        raise HTTPException(status_code=409, detail="This task is not archived.")
    duplicate = db.scalar(
        select(RoadmapTask.id).where(
            RoadmapTask.roadmap_id == roadmap.id,
            RoadmapTask.archived_at.is_(None),
            RoadmapTask.dedupe_key == task.dedupe_key,
            RoadmapTask.id != task.id,
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="An equivalent task is already in the roadmap.")
    task.archived_at, task.archive_reason = None, ""
    phase = _phase(db, roadmap, task.phase_id)
    _place(db, phase, task, None)
    _after_change(db, roadmap)
    rm.log_event(db, roadmap, "task_restored", f"Task restored: {task.title}")
    db.commit()
    return detail(db, roadmap)


class RegenerateIn(BaseModel):
    phase_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    all_phases: bool = False
    use_ai: bool = False
    replace_edited: bool = False
    include_optional: bool = True


@router.post("/{roadmap_id}/regenerate")
def regenerate(
    roadmap_id: uuid.UUID,
    body: RegenerateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Rebuild selected phases from the CURRENT skill profile. Completed and in-progress work is always kept."""
    enforce(request, "roadmap-regenerate", limit=30, window_seconds=3600, subject=str(user.id))
    roadmap = _load(db, user, roadmap_id, lock=True, writable=True)
    if roadmap.role_id is None:
        raise HTTPException(
            status_code=409,
            detail="The career role of this roadmap was deleted, so it cannot be regenerated.",
        )
    role = get_role(db, user, roadmap.role_id)
    phases = list(
        db.scalars(
            select(RoadmapPhase).where(RoadmapPhase.roadmap_id == roadmap.id).order_by(RoadmapPhase.position)
        )
    )
    selected = phases if body.all_phases else [p for p in phases if p.id in set(body.phase_ids)]
    if not selected:
        raise HTTPException(status_code=422, detail="Choose at least one phase to regenerate.")
    profile = db.get(LearnerProfile, user.id)
    gap = gap_service.analyse(db, user.id, role)
    items = {i["skill_id"]: i for i in rm.gap_items_for_plan(gap, body.include_optional)}
    skills = {
        s.id: s
        for s in db.scalars(
            select(Skill).where(Skill.id.in_([uuid.UUID(i["skill_id"]) for i in gap["items"]]))
        )
    }
    fresh: dict[uuid.UUID, list[rm.TaskSpec]] = {}
    notes: list[str] = []
    source_ai = False
    for phase in selected:
        chunk = [items[s] for s in phase.skill_ids if s in items]
        if not chunk:
            fresh[phase.id] = []
            continue
        index = phases.index(phase)
        previous = None
        if index > 0:
            previous = (
                ", ".join(
                    skills[uuid.UUID(s)].name for s in phases[index - 1].skill_ids if uuid.UUID(s) in skills
                )
                or None
            )
        spec = rm.build_phase(index + 1, chunk, skills, role, profile, previous)
        if body.use_ai:
            enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
            try:
                formats, _ = rm.learner_prefs(profile)
                ai_specs, _meta = ai_tasks.plan_phase_tasks(
                    db,
                    user.id,
                    [skills[s] for s in spec.skill_ids],
                    items,
                    roadmap.weekly_hours,
                    formats,
                    profile.explanation_level if profile else "beginner",
                )
                spec.tasks, source_ai = ai_specs, True
            except (AIError, ai_tasks.QuotaExceeded) as exc:
                notes.append(ai_tasks._ai_failure(exc))
        fresh[phase.id] = spec.tasks
    added_phases = 0
    if body.all_phases:
        covered = {s for p in phases for s in p.skill_ids}
        uncovered = [i for sid, i in items.items() if sid not in covered]
        for start in range(0, len(uncovered), rm.SKILLS_PER_PHASE):
            chunk = uncovered[start : start + rm.SKILLS_PER_PHASE]
            spec = rm.build_phase(len(phases) + 1, chunk, skills, role, profile, None)
            phase = RoadmapPhase(
                roadmap_id=roadmap.id,
                user_id=user.id,
                position=len(phases),
                title=spec.title,
                description=spec.description,
                skill_ids=[str(s) for s in spec.skill_ids],
            )
            db.add(phase)
            db.flush()
            phases.append(phase)
            selected.append(phase)
            fresh[phase.id] = spec.tasks
            added_phases += 1
    _task_limit(db, roadmap, sum(len(v) for v in fresh.values()) // 2)
    summary = rm.regenerate_phases(db, roadmap, selected, fresh, replace_edited=body.replace_edited)
    if source_ai:
        roadmap.source = "ai"
    roadmap.plan_notes = list(roadmap.plan_notes) + notes[:1]
    rm.refresh_status(roadmap, rm.ordered_tasks(db, roadmap))
    db.commit()
    out = detail(db, roadmap)
    out["regeneration"] = {**summary, "new_phases": added_phases, "notices": notes[:1]}
    return out


@router.get("/{roadmap_id}/weeks/{week}")
def week_view(
    roadmap_id: uuid.UUID, week: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    roadmap = _load(db, user, roadmap_id)
    tasks = [t for t in rm.ordered_tasks(db, roadmap) if t.week == week]
    names = _skill_names(db, {t.skill_id for t in tasks})
    start = rm.week_start(roadmap, week)
    return {
        "week": week,
        "starts_on": start.isoformat(),
        "ends_on": (start + timedelta(days=6)).isoformat(),
        "tasks": [task_out(t, names) for t in tasks],
        "planned_minutes": sum(t.estimated_minutes for t in tasks),
        "weeks_total": max(
            1,
            math.ceil(
                sum(t.estimated_minutes for t in rm.ordered_tasks(db, roadmap))
                / max(30, roadmap.weekly_hours * 60)
            ),
        ),
    }
