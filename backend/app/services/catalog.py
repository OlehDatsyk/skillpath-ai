"""Catalogue visibility helpers: curated rows are visible to everyone, custom rows only to their owner."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.deps import not_found
from app.models import CareerRole, RoleSkill, Skill, SkillHistory, User, UserSkill


def visible_skill_filter(user: User):  # type: ignore[no-untyped-def]
    return or_(Skill.owner_user_id.is_(None), Skill.owner_user_id == user.id)


def visible_role_filter(user: User):  # type: ignore[no-untyped-def]
    return or_(CareerRole.owner_user_id.is_(None), CareerRole.owner_user_id == user.id)


def get_skill(db: Session, user: User, skill_id: uuid.UUID | str) -> Skill:
    try:
        sid = uuid.UUID(str(skill_id))
    except ValueError as exc:
        raise not_found("Skill") from exc
    skill = db.scalar(select(Skill).where(Skill.id == sid, visible_skill_filter(user)))
    if skill is None:
        raise not_found("Skill")
    return skill


def get_role(db: Session, user: User, role_id: uuid.UUID | str) -> CareerRole:
    try:
        rid = uuid.UUID(str(role_id))
    except ValueError as exc:
        raise not_found("Career role") from exc
    role = db.scalar(
        select(CareerRole)
        .where(CareerRole.id == rid, visible_role_filter(user))
        .options(
            selectinload(CareerRole.requirements).selectinload(RoleSkill.skill).selectinload(Skill.category)
        )
    )
    if role is None:
        raise not_found("Career role")
    return role


def upsert_user_skill(
    db: Session,
    user: User,
    skill: Skill,
    *,
    level: int,
    confidence: int,
    notes: str | None = None,
    last_practiced_on: date | None = None,
    source: str = "self",
) -> UserSkill:
    """Create or update a self-assessment and record the change in the skill history."""
    us = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill.id))
    if us is None:
        count = (
            db.scalar(select(func.count()).select_from(UserSkill).where(UserSkill.user_id == user.id)) or 0
        )
        if count >= get_settings().max_user_skills:
            raise HTTPException(
                status_code=409, detail="Your skill profile has reached the maximum number of skills."
            )
        us = UserSkill(
            user_id=user.id, skill_id=skill.id, level=level, confidence=confidence, notes=notes or ""
        )
        us.skill = skill
        db.add(us)
        db.add(
            SkillHistory(
                user_id=user.id,
                skill_id=skill.id,
                old_level=None,
                new_level=level,
                old_confidence=None,
                new_confidence=confidence,
                source=source,
            )
        )
    else:
        if us.level != level or us.confidence != confidence:
            db.add(
                SkillHistory(
                    user_id=user.id,
                    skill_id=skill.id,
                    old_level=us.level,
                    new_level=level,
                    old_confidence=us.confidence,
                    new_confidence=confidence,
                    source=source,
                )
            )
        us.level, us.confidence = level, confidence
        if notes is not None:
            us.notes = notes
    if last_practiced_on is not None:
        us.last_practiced_on = last_practiced_on
    db.flush()
    return us
