"""Onboarding and learning preferences."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import EXPERIENCE_LEVELS, LEARNING_FORMATS, LearnerProfile, User
from app.schemas import profile_out
from app.services.catalog import get_role, get_skill, upsert_user_skill

router = APIRouter(prefix="/api/profile", tags=["profile"])

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _clean_list(
    values: list[str], allowed: tuple[str, ...] | None, limit: int, max_len: int = 60
) -> list[str]:
    out: list[str] = []
    for value in values:
        value = " ".join(str(value).split())[:max_len]
        if not value or value in out:
            continue
        if allowed is not None and value not in allowed:
            raise ValueError(f"unsupported value {value!r}")
        out.append(value)
    return out[:limit]


class ProfileIn(BaseModel):
    experience_level: Literal["new", "some", "working", "experienced"] | None = None
    experience_summary: str | None = Field(default=None, max_length=4000)
    current_role: str | None = Field(default=None, max_length=160)
    interests: list[str] | None = Field(default=None, max_length=20)
    career_goal: str | None = Field(default=None, max_length=2000)
    target_role_id: uuid.UUID | None = None
    clear_target_role: bool = False
    weekly_hours: float | None = Field(default=None, ge=0.5, le=60)
    study_days: list[str] | None = Field(default=None, max_length=7)
    preferred_formats: list[str] | None = Field(default=None, max_length=6)
    target_weeks: int | None = Field(default=None, ge=1, le=156)
    explanation_level: Literal["beginner", "intermediate", "advanced"] | None = None

    @field_validator("interests")
    @classmethod
    def _interests(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_list(v, None, 12)

    @field_validator("study_days")
    @classmethod
    def _days(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_list([d.lower()[:3] for d in v], DAYS, 7)

    @field_validator("preferred_formats")
    @classmethod
    def _formats(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_list(v, LEARNING_FORMATS, 6)


class InitialSkill(BaseModel):
    skill_id: uuid.UUID
    level: int = Field(ge=0, le=4)
    confidence: int = Field(default=3, ge=1, le=5)


class OnboardingIn(ProfileIn):
    experience_level: Literal["new", "some", "working", "experienced"] = "new"
    weekly_hours: float = Field(ge=0.5, le=60)
    target_weeks: int = Field(ge=1, le=156)
    preferred_formats: list[str] = Field(min_length=1, max_length=6)
    skills: list[InitialSkill] = Field(default_factory=list, max_length=100)

    @field_validator("preferred_formats")
    @classmethod
    def _formats_required(cls, v: list[str]) -> list[str]:
        return _clean_list(v, LEARNING_FORMATS, 6)


def _profile(db: Session, user: User) -> LearnerProfile:
    profile = db.get(LearnerProfile, user.id)
    if profile is None:
        profile = LearnerProfile(user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


def _apply(db: Session, user: User, profile: LearnerProfile, body: ProfileIn) -> None:
    data = body.model_dump(exclude_unset=True, exclude={"skills", "clear_target_role", "target_role_id"})
    for key, value in data.items():
        if value is not None:
            setattr(profile, key, value.strip() if isinstance(value, str) else value)
    if body.clear_target_role:
        profile.target_role_id = None
    elif body.target_role_id is not None:
        profile.target_role_id = get_role(db, user, body.target_role_id).id


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    profile = _profile(db, user)
    db.commit()
    return {
        "profile": profile_out(profile),
        "options": {"experience_levels": EXPERIENCE_LEVELS, "formats": LEARNING_FORMATS, "days": DAYS},
    }


@router.put("")
def update_profile(
    body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object] | None:
    profile = _profile(db, user)
    _apply(db, user, profile, body)
    db.commit()
    return profile_out(profile)


@router.post("/onboarding")
def complete_onboarding(
    body: OnboardingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object] | None:
    """Save every onboarding answer at once, plus an initial self-assessment of skills."""
    profile = _profile(db, user)
    _apply(db, user, profile, body)
    seen: set[uuid.UUID] = set()
    for item in body.skills:
        if item.skill_id in seen:
            continue
        seen.add(item.skill_id)
        skill = get_skill(db, user, item.skill_id)
        upsert_user_skill(db, user, skill, level=item.level, confidence=item.confidence, source="onboarding")
    profile.onboarding_completed_at = profile.onboarding_completed_at or datetime.now(UTC)
    db.commit()
    return profile_out(profile)
