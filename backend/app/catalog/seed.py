"""Idempotent seeding of the curated catalogue (run at start-up and by ``python -m app.catalog.seed``).

Curated rows are matched by slug and updated in place, so improving the catalogue never breaks learners' data.
Skills or roles removed from the catalogue are left in the database (learners may still reference them).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.data import CATEGORIES, ROLE_REFERENCE_NOTE, ROLES, SKILLS
from app.models import CareerRole, RoleSkill, Skill, SkillCategory


def seed_catalog(db: Session) -> dict[str, int]:
    categories: dict[str, SkillCategory] = {c.slug: c for c in db.scalars(select(SkillCategory)).all()}
    for position, data in enumerate(CATEGORIES):
        cat = categories.get(data["slug"])
        if cat is None:
            cat = SkillCategory(slug=data["slug"])
            db.add(cat)
            categories[data["slug"]] = cat
        cat.name, cat.description, cat.position = data["name"], data["description"], position
    db.flush()

    skills: dict[str, Skill] = {
        s.slug: s for s in db.scalars(select(Skill).where(Skill.owner_user_id.is_(None))).all()
    }
    for data in SKILLS:
        skill = skills.get(data["slug"])
        if skill is None:
            skill = Skill(slug=data["slug"], owner_user_id=None)
            db.add(skill)
            skills[data["slug"]] = skill
        skill.name = data["name"]
        skill.category_id = categories[data["category"]].id
        skill.description = data["description"]
        skill.topics = list(data["topics"])
        skill.hours_per_level = float(data["hours_per_level"])
        skill.references = list(data["references"])
    db.flush()

    roles: dict[str, CareerRole] = {
        r.slug: r for r in db.scalars(select(CareerRole).where(CareerRole.owner_user_id.is_(None))).all()
    }
    for data in ROLES:
        role = roles.get(data["slug"])
        if role is None:
            role = CareerRole(slug=data["slug"], owner_user_id=None)
            db.add(role)
            roles[data["slug"]] = role
        for field in (
            "title",
            "family",
            "summary",
            "description",
            "responsibilities",
            "learning_areas",
            "example_projects",
        ):
            setattr(role, field, data[field])
        role.reference_note = ROLE_REFERENCE_NOTE
        db.flush()
        wanted = {skills[r["skill"]].id: r for r in data["requirements"]}
        existing = {
            rs.skill_id: rs for rs in db.scalars(select(RoleSkill).where(RoleSkill.role_id == role.id))
        }
        for skill_id, rs in existing.items():
            if skill_id not in wanted:
                db.delete(rs)
        for skill_id, req in wanted.items():
            found = existing.get(skill_id)
            rs = found if found is not None else RoleSkill(role_id=role.id, skill_id=skill_id)
            if found is None:
                db.add(rs)
            rs.importance, rs.required_level, rs.weight = (
                req["importance"],
                req["required_level"],
                req["weight"],
            )
    db.flush()
    return {"categories": len(CATEGORIES), "skills": len(SKILLS), "roles": len(ROLES)}


if __name__ == "__main__":  # pragma: no cover
    from app.db import session_scope

    with session_scope() as session:
        print(seed_catalog(session))
