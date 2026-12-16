"""Skill catalogue and career pathways.

Curated skills and roles are readable by every signed-in learner; only administrators can change them.
Learners can add private custom skills and roles that nobody else can see.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import get_current_user
from app.models import CareerRole, Role, RoleSkill, Skill, SkillCategory, User
from app.schemas import role_out, skill_out
from app.services.catalog import get_role, get_skill, visible_role_filter, visible_skill_filter
from app.services.roadmap import slugify

router = APIRouter(prefix="/api/catalog", tags=["catalog"])

MAX_CUSTOM_SKILLS = 100
MAX_CUSTOM_ROLES = 30


def _can_edit(user: User, owner_id: uuid.UUID | None) -> bool:
    return owner_id == user.id if owner_id is not None else user.role == Role.ADMIN.value


@router.get("/categories")
def categories(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict[str, object]]:
    rows = db.scalars(select(SkillCategory).order_by(SkillCategory.position)).all()
    return [{"id": str(c.id), "slug": c.slug, "name": c.name, "description": c.description} for c in rows]


@router.get("/skills")
def list_skills(
    q: str | None = Query(default=None, max_length=100),
    category_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    query = select(Skill).where(visible_skill_filter(user)).options(selectinload(Skill.category))
    if q:
        like = f"%{q.lower()}%"
        query = query.where(or_(func.lower(Skill.name).like(like), func.lower(Skill.description).like(like)))
    if category_id:
        query = query.where(Skill.category_id == category_id)
    skills = db.scalars(query.join(SkillCategory).order_by(SkillCategory.position, Skill.name)).all()
    return [skill_out(s) for s in skills]


class SkillIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category_id: uuid.UUID
    description: str = Field(default="", max_length=2000)
    topics: list[str] = Field(default_factory=list, max_length=12)
    hours_per_level: float = Field(default=10, ge=1, le=200)
    curated: bool = False


@router.post("/skills", status_code=status.HTTP_201_CREATED)
def create_skill(
    body: SkillIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    if body.curated and user.role != Role.ADMIN.value:
        raise HTTPException(status_code=403, detail="Only administrators can add curated skills.")
    if db.get(SkillCategory, body.category_id) is None:
        raise HTTPException(status_code=422, detail="Unknown category.")
    owner = None if body.curated else user.id
    if owner is not None:
        count = db.scalar(select(func.count()).select_from(Skill).where(Skill.owner_user_id == user.id)) or 0
        if count >= MAX_CUSTOM_SKILLS:
            raise HTTPException(
                status_code=409, detail="You have reached the maximum number of custom skills."
            )
    name = " ".join(body.name.split())
    slug = slugify(name) or "skill"
    clash = db.scalar(
        select(Skill.id).where(
            visible_skill_filter(user), or_(Skill.slug == slug, func.lower(Skill.name) == name.lower())
        )
    )
    if clash:
        raise HTTPException(status_code=409, detail="A skill with this name already exists. Use it instead.")
    skill = Skill(
        slug=slug,
        name=name,
        category_id=body.category_id,
        description=body.description.strip(),
        topics=[" ".join(t.split())[:120] for t in body.topics if t.strip()],
        hours_per_level=body.hours_per_level,
        owner_user_id=owner,
    )
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill_out(skill)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(
    skill_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    skill = get_skill(db, user, skill_id)
    if not _can_edit(user, skill.owner_user_id):
        raise HTTPException(status_code=403, detail="Curated skills can only be changed by administrators.")
    if skill.owner_user_id is None and db.scalar(
        select(func.count()).select_from(RoleSkill).where(RoleSkill.skill_id == skill.id)
    ):
        raise HTTPException(
            status_code=409, detail="This curated skill is used by career roles; remove it from them first."
        )
    db.delete(skill)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/roles")
def list_roles(
    q: str | None = Query(default=None, max_length=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    query = (
        select(CareerRole)
        .where(visible_role_filter(user))
        .options(selectinload(CareerRole.requirements))
        .order_by(CareerRole.owner_user_id.is_not(None), CareerRole.family, CareerRole.title)
    )
    if q:
        like = f"%{q.lower()}%"
        query = query.where(
            or_(func.lower(CareerRole.title).like(like), func.lower(CareerRole.summary).like(like))
        )
    return [role_out(r) for r in db.scalars(query).all()]


@router.get("/roles/{role_id}")
def role_detail(
    role_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    return role_out(get_role(db, user, role_id), detail=True)


class RequirementIn(BaseModel):
    skill_id: uuid.UUID
    importance: Literal["core", "optional"] = "core"
    required_level: int = Field(ge=1, le=4)


class RoleIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    family: str = Field(default="Custom", max_length=80)
    summary: str = Field(default="", max_length=400)
    description: str = Field(default="", max_length=4000)
    responsibilities: list[str] = Field(default_factory=list, max_length=12)
    learning_areas: list[str] = Field(default_factory=list, max_length=12)
    example_projects: list[str] = Field(default_factory=list, max_length=12)
    requirements: list[RequirementIn] = Field(min_length=1, max_length=40)
    curated: bool = False


def _lines(values: list[str]) -> list[str]:
    return [" ".join(v.split())[:300] for v in values if v.strip()]


def _apply_role(db: Session, user: User, role: CareerRole, body: RoleIn) -> None:
    role.title = " ".join(body.title.split())
    role.family = body.family.strip() or "Custom"
    role.summary = body.summary.strip()
    role.description = body.description.strip()
    role.responsibilities = _lines(body.responsibilities)
    role.learning_areas = _lines(body.learning_areas)
    role.example_projects = _lines(body.example_projects)
    if role.owner_user_id is not None:
        role.reference_note = "Custom role created by you. It is private to your account."
    role.requirements.clear()
    db.flush()
    seen: set[uuid.UUID] = set()
    for req in body.requirements:
        if req.skill_id in seen:
            continue
        seen.add(req.skill_id)
        skill = get_skill(db, user, req.skill_id)
        if role.owner_user_id is None and skill.owner_user_id is not None:
            raise HTTPException(status_code=422, detail="Curated roles can only use curated skills.")
        role.requirements.append(
            RoleSkill(
                skill_id=skill.id,
                importance=req.importance,
                required_level=req.required_level,
                weight=1.0 if req.importance == "core" else 0.5,
            )
        )


@router.post("/roles", status_code=status.HTTP_201_CREATED)
def create_role(
    body: RoleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    if body.curated and user.role != Role.ADMIN.value:
        raise HTTPException(status_code=403, detail="Only administrators can add curated roles.")
    owner = None if body.curated else user.id
    if owner is not None:
        count = (
            db.scalar(select(func.count()).select_from(CareerRole).where(CareerRole.owner_user_id == user.id))
            or 0
        )
        if count >= MAX_CUSTOM_ROLES:
            raise HTTPException(
                status_code=409, detail="You have reached the maximum number of custom roles."
            )
    role = CareerRole(
        slug=f"{slugify(body.title) or 'role'}-{uuid.uuid4().hex[:6]}", title=body.title, owner_user_id=owner
    )
    db.add(role)
    _apply_role(db, user, role, body)
    db.commit()
    return role_out(get_role(db, user, role.id), detail=True)


@router.put("/roles/{role_id}")
def update_role(
    role_id: uuid.UUID, body: RoleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    role = get_role(db, user, role_id)
    if not _can_edit(user, role.owner_user_id):
        raise HTTPException(status_code=403, detail="Curated roles can only be changed by administrators.")
    _apply_role(db, user, role, body)
    db.commit()
    db.expire_all()
    return role_out(get_role(db, user, role.id), detail=True)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(
    role_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    role = get_role(db, user, role_id)
    if not _can_edit(user, role.owner_user_id):
        raise HTTPException(status_code=403, detail="Curated roles can only be changed by administrators.")
    db.delete(role)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
