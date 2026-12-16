"""Roadmap generation, scheduling and safe updates.

Rules that protect a learner's progress (all covered by tests):

* Completed, in-progress and skipped tasks are never removed or rewritten by regeneration.
* Tasks the learner created or edited are kept by regeneration unless they explicitly ask to replace them.
* Regeneration never adds a task whose ``dedupe_key`` matches a task already in the roadmap (in any status).
* Unstarted generated tasks that a regeneration would recreate unchanged are kept as they are (no churn).
* Tasks are never hard-deleted: removing or replacing a task archives it, and archived tasks can be restored.
* Every change is written to the roadmap's event log with counts of what was kept, added and archived.
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    LEVELS,
    CareerRole,
    LearnerProfile,
    Roadmap,
    RoadmapEvent,
    RoadmapPhase,
    RoadmapTask,
    Skill,
)

SKILLS_PER_PHASE = 3
MIN_TASK_MINUTES = 15
MAX_TASK_MINUTES = 600
PROTECTED_STATUSES = ("done", "in_progress", "skipped")

EXPERIENCE_FACTOR = {"new": 1.2, "some": 1.0, "working": 0.9, "experienced": 0.85}

FORMAT_HINTS = {
    "reading": "Read the official documentation or a book chapter on this and write a short summary in your own words.",
    "video": "Watch an introductory lesson on this from a source you trust, pausing to try each example.",
    "hands_on": "Type out and run every example yourself, then change one thing and predict the result.",
    "projects": "Apply it straight away in your current mini-project.",
    "quizzes": "Finish with a few practice questions in the Quiz centre.",
    "mentoring": "Explain what you learned to a peer or mentor and ask them one question about it.",
}


@dataclass
class TaskSpec:
    kind: str
    title: str
    description: str
    minutes: int
    skill_id: uuid.UUID | None
    dedupe_key: str
    origin: str = "generated"


@dataclass
class PhaseSpec:
    title: str
    description: str
    skill_ids: list[uuid.UUID]
    tasks: list[TaskSpec] = field(default_factory=list)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def round_minutes(value: float) -> int:
    return int(max(MIN_TASK_MINUTES, min(MAX_TASK_MINUTES, round(value / 15) * 15)))


def topic_groups(topics: list[str]) -> list[list[str]]:
    """Split a skill's ordered topics into beginner / intermediate / advanced groups."""
    if not topics:
        return [["Core concepts"], ["Applying it in practice"], ["Advanced use"]]
    n = len(topics)
    a, b = math.ceil(n / 3), math.ceil(2 * n / 3)
    groups = [topics[:a], topics[a:b], topics[b:]]
    return [g or [topics[-1]] for g in groups]


def format_hint(formats: list[str]) -> str:
    hints = [FORMAT_HINTS[f] for f in formats if f in FORMAT_HINTS]
    return " ".join(hints[:2]) if hints else FORMAT_HINTS["hands_on"]


def skill_tasks(
    skill: Skill, current: int, required: int, formats: list[str], factor: float, low_confidence: bool
) -> list[TaskSpec]:
    """Topic and exercise tasks that take a learner from ``current`` to ``required`` for one skill."""
    tasks: list[TaskSpec] = []
    groups = topic_groups(list(skill.topics or []))
    hint = format_hint(formats)
    if low_confidence and current > 0:
        tasks.append(
            TaskSpec(
                "revision",
                f"Refresh what you know: {skill.name}",
                f"You rated your confidence low. Review the {LEVELS[current].lower()}-level basics of {skill.name} "
                "and note anything that still feels unclear.",
                round_minutes(60 * factor),
                skill.id,
                f"{skill.slug}:revision:refresh-{current}",
            )
        )
    for step in range(current + 1, required + 1):
        step_minutes = skill.hours_per_level * 60 * factor
        group = groups[min(step, 3) - 1]
        prefix = "Deepen: " if step == 4 else ""
        per_topic = step_minutes * 0.6 / len(group)
        for topic in group:
            tasks.append(
                TaskSpec(
                    "topic",
                    f"{prefix}{skill.name}: {topic}",
                    f"Goal: reach {LEVELS[step]} level in {skill.name}. {hint}",
                    round_minutes(per_topic),
                    skill.id,
                    f"{skill.slug}:topic:{step}:{slugify(topic)}",
                )
            )
        tasks.append(
            TaskSpec(
                "exercise",
                f"Practice {skill.name} ({LEVELS[step]})",
                f"Solve two or three small exercises that use: {', '.join(group)}. Write down what was hard and look it up.",
                round_minutes(step_minutes * 0.4),
                skill.id,
                f"{skill.slug}:exercise:{step}",
            )
        )
    return tasks


def learner_prefs(profile: LearnerProfile | None) -> tuple[list[str], float]:
    formats = list(profile.preferred_formats) if profile and profile.preferred_formats else ["hands_on"]
    factor = EXPERIENCE_FACTOR.get(profile.experience_level if profile else "some", 1.0)
    return formats, factor


def gap_items_for_plan(gap: dict[str, Any], include_optional: bool = True) -> list[dict[str, Any]]:
    return [i for i in gap["items"] if i["priority"] > 0 and (include_optional or i["importance"] == "core")]


def build_phase(
    number: int,
    chunk: list[dict[str, Any]],
    skills: dict[uuid.UUID, Skill],
    role: CareerRole | None,
    profile: LearnerProfile | None,
    previous_names: str | None,
) -> PhaseSpec:
    """Tasks for one phase covering up to three gap items (rule-based, deterministic)."""
    formats, factor = learner_prefs(profile)
    examples = list(role.example_projects) if role else []
    chunk_skills = [skills[uuid.UUID(i["skill_id"])] for i in chunk]
    names = ", ".join(s.name for s in chunk_skills)
    phase = PhaseSpec(
        title=f"Phase {number}: {names}",
        description=(
            "Highest-priority gaps first. "
            + "; ".join(f"{i['skill_name']}: {i['current_label']} → {i['required_label']}" for i in chunk)
        ),
        skill_ids=[s.id for s in chunk_skills],
    )
    if previous_names:
        phase.tasks.append(
            TaskSpec(
                "revision",
                f"Revision session: {previous_names}",
                "Spaced revision of the previous phase: re-read your notes, redo one exercise from memory, and list "
                "what you would explain differently now.",
                round_minutes(45 * factor),
                None,
                f"revision:{slugify(previous_names)}",
            )
        )
    for item, skill in zip(chunk, chunk_skills, strict=True):
        if item["status"] == "self_reported":
            phase.tasks.append(
                TaskSpec(
                    "mini_project",
                    f"Show your {skill.name} skills",
                    "Your self-assessment already meets this requirement. Build or document a small piece of work "
                    f"that uses {skill.name} and add it to your portfolio as evidence.",
                    round_minutes(120 * factor),
                    skill.id,
                    f"{skill.slug}:evidence",
                )
            )
            continue
        phase.tasks.extend(
            skill_tasks(
                skill, item["current_level"], item["required_level"], formats, factor, item["low_confidence"]
            )
        )
    if any(i["status"] != "self_reported" for i in chunk):
        idea = examples[number - 1] if number <= len(examples) else f"a small project that combines {names}"
        phase.tasks.append(
            TaskSpec(
                "mini_project",
                f"Mini-project: {idea}",
                f"Use what you learned in this phase ({names}). Keep the scope small enough to finish in the time "
                "shown, push it to a repository if you like, and record it in your portfolio.",
                round_minutes(min(480, 120 * len(chunk)) * factor),
                chunk_skills[0].id if len(chunk_skills) == 1 else None,
                f"project:{slugify(names)}",
            )
        )
        phase.tasks.append(
            TaskSpec(
                "checkpoint",
                f"Checkpoint quiz: {names}",
                "Take a checkpoint quiz in the Quiz centre for each skill of this phase. Aim for at least 70%, then "
                "update your self-assessment if it changed.",
                round_minutes(30 * len(chunk)),
                chunk_skills[0].id if len(chunk_skills) == 1 else None,
                f"checkpoint:{slugify(names)}",
            )
        )
    return phase


def plan_phases(
    gap: dict[str, Any],
    skills: dict[uuid.UUID, Skill],
    role: CareerRole | None,
    profile: LearnerProfile | None,
    include_optional: bool = True,
) -> list[PhaseSpec]:
    """Turn a gap analysis into phases of tasks (no dates yet)."""
    items = gap_items_for_plan(gap, include_optional)
    phases: list[PhaseSpec] = []
    previous: str | None = None
    for index in range(0, len(items), SKILLS_PER_PHASE):
        chunk = items[index : index + SKILLS_PER_PHASE]
        phase = build_phase(len(phases) + 1, chunk, skills, role, profile, previous)
        previous = ", ".join(skills[sid].name for sid in phase.skill_ids)
        phases.append(phase)
    return phases


# --------------------------------------------------------------------------- scheduling


def week_start(roadmap: Roadmap, week: int) -> date:
    return roadmap.start_date + timedelta(days=7 * (week - 1) + roadmap.paused_days_total)


def ordered_tasks(db: Session, roadmap: Roadmap, include_archived: bool = False) -> list[RoadmapTask]:
    query = (
        select(RoadmapTask)
        .join(RoadmapPhase, RoadmapPhase.id == RoadmapTask.phase_id)
        .where(RoadmapTask.roadmap_id == roadmap.id)
        .order_by(RoadmapPhase.position, RoadmapTask.position, RoadmapTask.created_at)
    )
    if not include_archived:
        query = query.where(RoadmapTask.archived_at.is_(None))
    return list(db.scalars(query))


def schedule(db: Session, roadmap: Roadmap) -> dict[str, Any]:
    """Assign weeks and due dates to every open task in order, filling each week up to the weekly budget.

    Done and skipped tasks keep their dates. Returns feasibility information against the target date.
    """
    capacity = max(30, int(roadmap.weekly_hours * 60))
    used = 0
    week = 1
    remaining_minutes = 0
    for task in ordered_tasks(db, roadmap):
        if task.status in ("done", "skipped"):
            continue
        minutes = max(1, task.estimated_minutes)
        remaining_minutes += minutes
        if used > 0 and used + minutes > capacity:
            week += max(1, math.ceil(used / capacity))
            used = 0
        task.week = week
        task.due_date = week_start(roadmap, week) + timedelta(days=6)
        used += minutes
    weeks_needed = week + max(0, math.ceil(used / capacity) - 1) if remaining_minutes else 0
    return feasibility(roadmap, remaining_minutes, weeks_needed)


def feasibility(roadmap: Roadmap, remaining_minutes: int, weeks_needed: int) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    plan_end = week_start(roadmap, max(weeks_needed, 1)) + timedelta(days=6) if weeks_needed else today
    available_days = (roadmap.target_date - max(today, roadmap.start_date)).days + 1
    available_weeks = max(0, available_days // 7)
    on_track = plan_end <= roadmap.target_date
    needed_hours = None
    if not on_track and available_weeks > 0:
        needed_hours = math.ceil(remaining_minutes / 60 / available_weeks * 2) / 2
    return {
        "remaining_minutes": remaining_minutes,
        "weeks_needed": weeks_needed,
        "projected_end_date": plan_end.isoformat(),
        "target_date": roadmap.target_date.isoformat(),
        "on_track": on_track,
        "weekly_hours": roadmap.weekly_hours,
        "weekly_hours_needed_for_target": needed_hours,
    }


def feasibility_notes(info: dict[str, Any]) -> list[str]:
    if info["on_track"]:
        return [
            f"At {info['weekly_hours']:g} h/week the remaining work fits before your target date "
            f"(projected finish {info['projected_end_date']})."
        ]
    notes = [
        f"At {info['weekly_hours']:g} h/week this plan needs about {info['weeks_needed']} weeks and would finish "
        f"around {info['projected_end_date']}, after your target date {info['target_date']}. Nothing was removed: "
        "choose how to adjust."
    ]
    if info["weekly_hours_needed_for_target"]:
        notes.append(f"Option: study about {info['weekly_hours_needed_for_target']:g} h/week instead.")
    notes.append("Option: move the target date, or leave optional skills out when you regenerate.")
    return notes


# --------------------------------------------------------------------------- persistence helpers


def log_event(db: Session, roadmap: Roadmap, kind: str, summary: str, **details: Any) -> None:
    db.add(
        RoadmapEvent(
            roadmap_id=roadmap.id, user_id=roadmap.user_id, kind=kind, summary=summary[:400], details=details
        )
    )


def add_tasks(
    db: Session, roadmap: Roadmap, phase: RoadmapPhase, specs: list[TaskSpec], start_position: int
) -> int:
    for offset, spec in enumerate(specs):
        db.add(
            RoadmapTask(
                roadmap_id=roadmap.id,
                phase_id=phase.id,
                user_id=roadmap.user_id,
                position=start_position + offset,
                kind=spec.kind,
                title=spec.title[:240],
                description=spec.description,
                skill_id=spec.skill_id,
                estimated_minutes=spec.minutes,
                origin=spec.origin,
                dedupe_key=spec.dedupe_key[:200],
            )
        )
    return len(specs)


def create_roadmap(
    db: Session,
    *,
    user_id: uuid.UUID,
    role: CareerRole,
    gap: dict[str, Any],
    phases: list[PhaseSpec],
    title: str,
    start_date: date,
    target_date: date,
    weekly_hours: float,
    source: str = "rules",
    ai_provider: str | None = None,
) -> tuple[Roadmap, dict[str, Any]]:
    roadmap = Roadmap(
        user_id=user_id,
        role_id=role.id,
        title=title[:200],
        start_date=start_date,
        target_date=target_date,
        weekly_hours=weekly_hours,
        source=source,
        ai_provider=ai_provider,
        gap_snapshot={
            k: gap[k]
            for k in ("readiness_percent", "evidence_backed_percent", "core_counts", "estimated_hours_core")
        },
    )
    db.add(roadmap)
    db.flush()
    count = 0
    for position, spec in enumerate(phases):
        phase = RoadmapPhase(
            roadmap_id=roadmap.id,
            user_id=user_id,
            position=position,
            title=spec.title[:200],
            description=spec.description,
            skill_ids=[str(s) for s in spec.skill_ids],
        )
        db.add(phase)
        db.flush()
        count += add_tasks(db, roadmap, phase, spec.tasks, 0)
    db.flush()
    info = schedule(db, roadmap)
    roadmap.plan_notes = feasibility_notes(info)
    log_event(
        db,
        roadmap,
        "generated",
        f"Roadmap generated with {len(phases)} phases and {count} tasks.",
        source=source,
    )
    return roadmap, info


def regenerate_phases(
    db: Session,
    roadmap: Roadmap,
    phases: list[RoadmapPhase],
    fresh: dict[uuid.UUID, list[TaskSpec]],
    *,
    replace_edited: bool = False,
) -> dict[str, Any]:
    """Replace the unstarted generated tasks of the given phases with ``fresh`` specs, preserving progress."""
    now = datetime.now(UTC)
    all_tasks = ordered_tasks(db, roadmap, include_archived=False)
    known_keys = {t.dedupe_key for t in all_tasks if t.dedupe_key}
    # Titles of work already done or kept anywhere in the roadmap: an AI or rule task with the same title is a duplicate.
    protected_titles = {slugify(t.title) for t in all_tasks if t.status in PROTECTED_STATUSES}
    summary = {
        "kept_completed": 0,
        "kept_in_progress": 0,
        "kept_user_tasks": 0,
        "kept_unchanged": 0,
        "archived": 0,
        "added": 0,
        "skipped_duplicates": 0,
    }
    for phase in phases:
        tasks = [t for t in all_tasks if t.phase_id == phase.id]
        # An unstarted generated task that the fresh plan would recreate identically is kept as it is, so
        # regenerating without changes does not churn the roadmap (and keeps the learner's ordering).
        fresh_keys = {spec.dedupe_key for spec in fresh.get(phase.id, [])}
        kept: list[RoadmapTask] = []
        for task in tasks:
            if task.status == "done":
                summary["kept_completed"] += 1
                kept.append(task)
            elif task.status in PROTECTED_STATUSES:
                summary["kept_in_progress"] += 1
                kept.append(task)
            elif (task.origin == "user" or task.edited_by_user) and not replace_edited:
                summary["kept_user_tasks"] += 1
                kept.append(task)
            elif task.origin != "user" and not task.edited_by_user and task.dedupe_key in fresh_keys:
                summary["kept_unchanged"] += 1
                kept.append(task)
            else:
                task.archived_at = now
                task.archive_reason = "regenerated"
                known_keys.discard(task.dedupe_key)
                summary["archived"] += 1
        kept_keys = {t.dedupe_key for t in kept}
        new_specs = []
        for spec in fresh.get(phase.id, []):
            title_key = slugify(spec.title)
            if spec.dedupe_key in kept_keys:
                continue  # already present (kept as it was)
            if spec.dedupe_key in known_keys or title_key in protected_titles:
                summary["skipped_duplicates"] += 1
                continue
            new_specs.append(spec)
            known_keys.add(spec.dedupe_key)
            protected_titles.add(title_key)
        for position, task in enumerate(kept):
            task.position = position
        summary["added"] += add_tasks(db, roadmap, phase, new_specs, len(kept))
        phase.generation += 1
    roadmap.version += 1
    db.flush()
    info = schedule(db, roadmap)
    roadmap.plan_notes = feasibility_notes(info)
    log_event(
        db,
        roadmap,
        "regenerated",
        f"Regenerated {len(phases)} phase(s): kept {summary['kept_completed']} completed and "
        f"{summary['kept_unchanged']} unchanged, added {summary['added']}, archived {summary['archived']} unstarted task(s).",
        phases=[str(p.id) for p in phases],
        **summary,
    )
    return {**summary, "feasibility": info}


def refresh_status(roadmap: Roadmap, tasks: list[RoadmapTask]) -> None:
    """Mark a roadmap completed when every open task is done, and active again when work is reopened."""
    open_tasks = [t for t in tasks if t.archived_at is None]
    all_done = bool(open_tasks) and all(t.status in ("done", "skipped") for t in open_tasks)
    if all_done and roadmap.status == "active":
        roadmap.status = "completed"
    elif not all_done and roadmap.status == "completed":
        roadmap.status = "active"


def pause(db: Session, roadmap: Roadmap) -> None:
    roadmap.status = "paused"
    roadmap.paused_at = datetime.now(UTC)
    log_event(db, roadmap, "paused", "Learning paused. Due dates will move by the length of the pause.")


def resume(db: Session, roadmap: Roadmap) -> dict[str, Any]:
    days = 0
    if roadmap.paused_at is not None:
        paused_at = roadmap.paused_at if roadmap.paused_at.tzinfo else roadmap.paused_at.replace(tzinfo=UTC)
        days = max(0, (datetime.now(UTC).date() - paused_at.date()).days)
    roadmap.paused_days_total += days
    roadmap.target_date = roadmap.target_date + timedelta(days=days)
    roadmap.paused_at = None
    roadmap.status = "active"
    info = schedule(db, roadmap)
    roadmap.plan_notes = feasibility_notes(info)
    log_event(
        db,
        roadmap,
        "resumed",
        f"Learning resumed after {days} day(s); open tasks and the target date moved by {days} day(s).",
        days=days,
    )
    return info


def default_target(profile: LearnerProfile | None, start: date) -> date:
    weeks = profile.target_weeks if profile and profile.target_weeks else 12
    return start + timedelta(weeks=weeks)
