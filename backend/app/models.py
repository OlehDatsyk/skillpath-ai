"""Database models.

Isolation model: SkillPath accounts are personal. Every learner-owned row carries ``user_id`` and every query
filters by it, so one learner can never read or change another learner's profile, skills, roadmaps, quizzes,
projects or activity (an id that belongs to someone else yields 404). The only shared data is the curated
catalogue (skill categories, skills, career roles), which ordinary users can read but only admins can change.
Users can also add private custom skills and roles, visible only to them.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> uuid.UUID:
    return uuid.uuid4()


TZ = DateTime(timezone=True)


class Role(enum.StrEnum):
    """Account roles. Learners own their data; admins additionally curate the shared catalogue."""

    LEARNER = "learner"
    ADMIN = "admin"


# Proficiency scale used everywhere (self-assessment, role requirements, gap analysis).
LEVELS = {0: "None", 1: "Beginner", 2: "Intermediate", 3: "Advanced", 4: "Expert"}
EXPERIENCE_LEVELS = ("new", "some", "working", "experienced")
LEARNING_FORMATS = ("reading", "video", "hands_on", "projects", "quizzes", "mentoring")
EXPLANATION_LEVELS = ("beginner", "intermediate", "advanced")
TASK_KINDS = ("topic", "exercise", "mini_project", "revision", "checkpoint")
TASK_STATUSES = ("todo", "in_progress", "done", "skipped")
ROADMAP_STATUSES = ("active", "paused", "completed", "archived")
QUESTION_TYPES = ("single_choice", "multiple_choice", "short_answer", "practical")
PROJECT_STATUSES = ("idea", "in_progress", "completed")
EVIDENCE_KINDS = ("project", "link", "certificate", "course", "work", "note")


# --------------------------------------------------------------------------- accounts


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    full_name: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(20), default=Role.LEARNER.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)

    profile: Mapped[LearnerProfile | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    expires_at: Mapped[datetime] = mapped_column(TZ)
    revoked_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)


class AuditEvent(Base):
    """Security-relevant events. Details never contain passwords, tokens or learning content."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80))
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, index=True)


class LearnerProfile(Base):
    """Onboarding answers. Every field is optional except what the roadmap generator needs."""

    __tablename__ = "learner_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    experience_level: Mapped[str] = mapped_column(String(20), default="new")
    experience_summary: Mapped[str] = mapped_column(Text, default="")
    current_role: Mapped[str] = mapped_column(String(160), default="")
    interests: Mapped[list[str]] = mapped_column(JSON, default=list)
    career_goal: Mapped[str] = mapped_column(Text, default="")
    target_role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True
    )
    weekly_hours: Mapped[float] = mapped_column(Float, default=5.0)
    study_days: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_formats: Mapped[list[str]] = mapped_column(JSON, default=list)
    target_weeks: Mapped[int] = mapped_column(Integer, default=12)
    explanation_level: Mapped[str] = mapped_column(String(20), default="beginner")
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


# --------------------------------------------------------------------------- catalogue


class SkillCategory(Base):
    __tablename__ = "skill_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class Skill(Base):
    """A skill. Curated skills (owner_user_id NULL) are shared; custom skills belong to one learner."""

    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint("owner_user_id", "slug", name="uq_skills_owner_slug"),
        # NULL owners never clash in a plain unique constraint, so curated slugs get their own partial index.
        Index("uq_skills_curated_slug", "slug", unique=True, postgresql_where=text("owner_user_id IS NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(80), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skill_categories.id", ondelete="RESTRICT"))
    description: Mapped[str] = mapped_column(Text, default="")
    # Ordered study topics, used by the roadmap generator and the offline tutor.
    topics: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Rough study hours to move up one proficiency level (a planning estimate, not a promise).
    hours_per_level: Mapped[float] = mapped_column(Float, default=10.0)
    # Curated references: official documentation only, [{"title": ..., "url": ...}].
    references: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)

    category: Mapped[SkillCategory] = relationship()


class CareerRole(Base):
    """A career pathway. Curated roles are clearly labelled reference information, not job offers."""

    __tablename__ = "career_roles"
    __table_args__ = (
        UniqueConstraint("owner_user_id", "slug", name="uq_roles_owner_slug"),
        Index("uq_roles_curated_slug", "slug", unique=True, postgresql_where=text("owner_user_id IS NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(80), index=True)
    title: Mapped[str] = mapped_column(String(160))
    family: Mapped[str] = mapped_column(String(80), default="")
    summary: Mapped[str] = mapped_column(String(400), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    responsibilities: Mapped[list[str]] = mapped_column(JSON, default=list)
    learning_areas: Mapped[list[str]] = mapped_column(JSON, default=list)
    example_projects: Mapped[list[str]] = mapped_column(JSON, default=list)
    reference_note: Mapped[str] = mapped_column(Text, default="")
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)

    requirements: Mapped[list[RoleSkill]] = relationship(
        back_populates="role", cascade="all, delete-orphan", passive_deletes=True
    )


class RoleSkill(Base):
    __tablename__ = "role_skills"

    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("career_roles.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    importance: Mapped[str] = mapped_column(String(10), default="core")  # core | optional
    required_level: Mapped[int] = mapped_column(Integer, default=2)
    weight: Mapped[float] = mapped_column(Float, default=1.0)

    role: Mapped[CareerRole] = relationship(back_populates="requirements")
    skill: Mapped[Skill] = relationship()


# --------------------------------------------------------------------------- learner skills


class UserSkill(Base):
    """A self-assessment. Self-reported levels are never treated as verified qualifications."""

    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    level: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[int] = mapped_column(Integer, default=3)  # 1 (unsure) .. 5 (very sure)
    notes: Mapped[str] = mapped_column(Text, default="")
    last_practiced_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, onupdate=utcnow)

    skill: Mapped[Skill] = relationship()


class SkillHistory(Base):
    """Every change to a self-assessment, so learners can see how their skills developed."""

    __tablename__ = "skill_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    old_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    new_level: Mapped[int] = mapped_column(Integer)
    old_confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    new_confidence: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(30), default="self")  # self | onboarding | import
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, index=True)


class SkillEvidence(Base):
    """A link, project or note supporting a self-assessment. Links are stored, never verified."""

    __tablename__ = "skill_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="link")
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)


# --------------------------------------------------------------------------- roadmaps


class Roadmap(Base):
    __tablename__ = "roadmaps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")
    start_date: Mapped[date] = mapped_column(Date)
    target_date: Mapped[date] = mapped_column(Date)
    weekly_hours: Mapped[float] = mapped_column(Float, default=5.0)
    paused_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    paused_days_total: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(20), default="rules")  # rules | ai
    ai_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    gap_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    plan_notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, onupdate=utcnow)


class RoadmapPhase(Base):
    __tablename__ = "roadmap_phases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    skill_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    generation: Mapped[int] = mapped_column(Integer, default=1)


class RoadmapTask(Base):
    __tablename__ = "roadmap_tasks"
    __table_args__ = (Index("ix_tasks_roadmap_phase_pos", "roadmap_id", "phase_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"))
    phase_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roadmap_phases.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    week: Mapped[int] = mapped_column(Integer, default=1)
    kind: Mapped[str] = mapped_column(String(20), default="topic")
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str] = mapped_column(Text, default="")
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(20), default="todo")
    completed_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    actual_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    origin: Mapped[str] = mapped_column(String(20), default="generated")  # generated | ai | user
    edited_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    # Identifies "the same piece of work" across regenerations, so completed work is never duplicated.
    dedupe_key: Mapped[str] = mapped_column(String(200), default="")
    # Set when a regeneration replaces an unstarted task. Archived tasks are kept and shown, never silently lost.
    archived_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    archive_reason: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, onupdate=utcnow)


class RoadmapEvent(Base):
    """Change log of a roadmap: generation, edits, pauses, date changes, regenerations."""

    __tablename__ = "roadmap_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40))
    summary: Mapped[str] = mapped_column(String(400))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)


class StudySession(Base):
    """Logged study time: the source of every time-based statistic."""

    __tablename__ = "study_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("roadmap_tasks.id", ondelete="SET NULL"), nullable=True
    )
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    minutes: Mapped[int] = mapped_column(Integer)
    studied_on: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)


# --------------------------------------------------------------------------- quizzes


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    topic: Mapped[str] = mapped_column(String(200))
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("roadmap_tasks.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), default="quiz")  # quiz | checkpoint
    difficulty: Mapped[str] = mapped_column(String(20), default="beginner")
    source: Mapped[str] = mapped_column(String(20), default="bank")  # bank | ai | user
    ai_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    pass_percent: Mapped[int] = mapped_column(Integer, default=70)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)

    questions: Mapped[list[QuizQuestion]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="QuizQuestion.position",
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON, default=list)
    correct: Mapped[list[int]] = mapped_column(JSON, default=list)
    accepted_answers: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Practical questions: key ideas a good answer mentions (self-check rubric, not an automatic grade).
    rubric: Mapped[list[str]] = mapped_column(JSON, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
    points: Mapped[int] = mapped_column(Integer, default=1)
    # A learner can flag a question as wrong; flagged questions no longer count towards the score.
    flagged_at: Mapped[datetime | None] = mapped_column(TZ, nullable=True)
    flag_reason: Mapped[str] = mapped_column(String(500), default="")

    quiz: Mapped[Quiz] = relationship(back_populates="questions")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    quiz_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=0.0)
    percent: Mapped[float] = mapped_column(Float, default=0.0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    answers: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, index=True)


# --------------------------------------------------------------------------- portfolio


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    repo_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    demo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    started_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    skill_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    outcomes: Mapped[str] = mapped_column(Text, default="")
    roadmap_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("roadmap_tasks.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, onupdate=utcnow)


class EvidenceFile(Base):
    """An uploaded evidence file (screenshot, PDF certificate, notes). Stored in PostgreSQL, served as download."""

    __tablename__ = "evidence_files"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow)


# --------------------------------------------------------------------------- AI tutor


class TutorMessage(Base):
    """One tutor exchange (question and validated answer). Kept so learners can revisit explanations."""

    __tablename__ = "tutor_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(30))  # explain | exercise | review | study_plan | resources
    level: Mapped[str] = mapped_column(String(20), default="beginner")
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    prompt: Mapped[str] = mapped_column(Text)
    response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(20), default="builtin")  # builtin | ai
    ai_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZ, default=utcnow, index=True)


class AIUsage(Base):
    __tablename__ = "ai_usage"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0)
