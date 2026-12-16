"""The learner's skill profile: self-assessments, evidence links, history, and gap analysis."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import get_current_user, get_owned, not_found
from app.models import LEVELS, LearnerProfile, Project, Skill, SkillEvidence, SkillHistory, User, UserSkill
from app.schemas import evidence_out, iso, user_skill_out
from app.services import gap as gap_service
from app.services.catalog import get_role, get_skill, upsert_user_skill
from app.services.urls import check_url

router = APIRouter(prefix="/api", tags=["skills"])

MAX_EVIDENCE_PER_SKILL = 30


def _evidence_counts(db: Session, user: User) -> dict[uuid.UUID, int]:
    return dict(
        db.execute(  # type: ignore[arg-type]
            select(SkillEvidence.skill_id, func.count())
            .where(SkillEvidence.user_id == user.id)
            .group_by(SkillEvidence.skill_id)
        ).all()
    )


@router.get("/me/skills")
def list_my_skills(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    rows = db.scalars(
        select(UserSkill)
        .where(UserSkill.user_id == user.id)
        .options(selectinload(UserSkill.skill).selectinload(Skill.category))
    ).all()
    counts = _evidence_counts(db, user)
    rows = sorted(rows, key=lambda us: (us.skill.category.position, -us.level, us.skill.name))
    return [user_skill_out(us, counts.get(us.skill_id, 0)) for us in rows]


class UserSkillIn(BaseModel):
    skill_id: uuid.UUID
    level: int = Field(ge=0, le=4)
    confidence: int = Field(default=3, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=2000)
    last_practiced_on: date | None = None


@router.post("/me/skills", status_code=status.HTTP_201_CREATED)
def add_or_update_skill(
    body: UserSkillIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    skill = get_skill(db, user, body.skill_id)
    us = upsert_user_skill(
        db,
        user,
        skill,
        level=body.level,
        confidence=body.confidence,
        notes=body.notes,
        last_practiced_on=body.last_practiced_on,
    )
    db.commit()
    return user_skill_out(us, _evidence_counts(db, user).get(skill.id, 0))


class UserSkillPatch(BaseModel):
    level: int | None = Field(default=None, ge=0, le=4)
    confidence: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=2000)
    last_practiced_on: date | None = None


@router.patch("/me/skills/{user_skill_id}")
def update_skill(
    user_skill_id: uuid.UUID,
    body: UserSkillPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    us = get_owned(db, UserSkill, user_skill_id, user, "Skill")
    upsert_user_skill(
        db,
        user,
        us.skill,
        level=us.level if body.level is None else body.level,
        confidence=us.confidence if body.confidence is None else body.confidence,
        notes=body.notes,
        last_practiced_on=body.last_practiced_on,
    )
    db.commit()
    return user_skill_out(us, _evidence_counts(db, user).get(us.skill_id, 0))


@router.delete("/me/skills/{user_skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_skill(
    user_skill_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """Remove a skill from the profile. Its history and evidence are kept (they describe past learning)."""
    us = get_owned(db, UserSkill, user_skill_id, user, "Skill")
    db.add(
        SkillHistory(
            user_id=user.id,
            skill_id=us.skill_id,
            old_level=us.level,
            new_level=0,
            old_confidence=us.confidence,
            new_confidence=us.confidence,
            source="removed",
        )
    )
    db.delete(us)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/skill-history")
def skill_history(
    skill_id: uuid.UUID | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    query = (
        select(SkillHistory, Skill.name)
        .join(Skill, Skill.id == SkillHistory.skill_id)
        .where(SkillHistory.user_id == user.id)
        .order_by(SkillHistory.created_at.desc())
        .limit(limit)
    )
    if skill_id:
        query = query.where(SkillHistory.skill_id == skill_id)
    return [
        {
            "id": str(h.id),
            "skill_id": str(h.skill_id),
            "skill_name": name,
            "old_level": h.old_level,
            "new_level": h.new_level,
            "new_label": LEVELS.get(h.new_level, ""),
            "old_confidence": h.old_confidence,
            "new_confidence": h.new_confidence,
            "source": h.source,
            "created_at": iso(h.created_at),
        }
        for h, name in db.execute(query).all()
    ]


# --------------------------------------------------------------------------- evidence


class EvidenceIn(BaseModel):
    kind: Literal["project", "link", "certificate", "course", "work", "note"] = "link"
    title: str = Field(min_length=1, max_length=200)
    url: str | None = Field(default=None, max_length=500)
    description: str = Field(default="", max_length=2000)
    project_id: uuid.UUID | None = None

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return check_url(v) if v else None


@router.get("/me/skills/{skill_id}/evidence")
def list_evidence(
    skill_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    get_skill(db, user, skill_id)
    rows = db.scalars(
        select(SkillEvidence)
        .where(SkillEvidence.user_id == user.id, SkillEvidence.skill_id == skill_id)
        .order_by(SkillEvidence.created_at.desc())
    ).all()
    return [evidence_out(e) for e in rows]


@router.post("/me/skills/{skill_id}/evidence", status_code=status.HTTP_201_CREATED)
def add_evidence(
    skill_id: uuid.UUID,
    body: EvidenceIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    skill = get_skill(db, user, skill_id)
    count = (
        db.scalar(
            select(func.count())
            .select_from(SkillEvidence)
            .where(SkillEvidence.user_id == user.id, SkillEvidence.skill_id == skill.id)
        )
        or 0
    )
    if count >= MAX_EVIDENCE_PER_SKILL:
        raise HTTPException(
            status_code=409, detail="This skill already has the maximum number of evidence items."
        )
    if body.project_id is not None:
        get_owned(db, Project, body.project_id, user, "Project")
    evidence = SkillEvidence(
        user_id=user.id,
        skill_id=skill.id,
        kind=body.kind,
        title=body.title.strip(),
        url=body.url,
        description=body.description.strip(),
        project_id=body.project_id,
    )
    db.add(evidence)
    db.commit()
    return evidence_out(evidence)


@router.delete("/me/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(
    evidence_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.delete(get_owned(db, SkillEvidence, evidence_id, user, "Evidence"))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- gap analysis


@router.get("/gap")
def gap_analysis(
    role_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    if role_id is None:
        profile = db.get(LearnerProfile, user.id)
        if profile is None or profile.target_role_id is None:
            raise not_found("Target role (choose one in the career explorer)")
        role_id = profile.target_role_id
    return gap_service.analyse(db, user.id, get_role(db, user, role_id))


@router.get("/gap/compare")
def compare_roles(
    role_ids: str = Query(min_length=36, max_length=400),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    ids = list(dict.fromkeys(r.strip() for r in role_ids.split(",") if r.strip()))[:5]
    out: list[dict[str, object]] = []
    for rid in ids:
        result = gap_service.analyse(db, user.id, get_role(db, user, rid))
        out.append(
            {
                k: result[k]
                for k in (
                    "role",
                    "readiness_percent",
                    "evidence_backed_percent",
                    "optional_coverage_percent",
                    "core_counts",
                    "estimated_hours_core",
                )
            }
        )
    return out
