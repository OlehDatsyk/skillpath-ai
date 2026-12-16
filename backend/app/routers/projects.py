"""Project portfolio: learning projects, repository links (never verified), evidence files and summaries."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, date, datetime
from typing import Any, Literal
from urllib.parse import quote, unquote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, undefer

from app.ai import tasks as ai_tasks
from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_owned, not_found
from app.models import EvidenceFile, Project, RoadmapTask, Skill, User
from app.ratelimit import enforce
from app.schemas import file_out, project_out
from app.services import uploads
from app.services.catalog import get_skill
from app.services.urls import check_github_repo, check_url

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _names(db: Session, user: User, projects: list[Project]) -> dict[str, str]:
    ids = {uuid.UUID(s) for p in projects for s in (p.skill_ids or [])}
    if not ids:
        return {}
    return {str(i): n for i, n in db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(ids))).all()}


def _files(db: Session, project_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[EvidenceFile]]:
    out: dict[uuid.UUID, list[EvidenceFile]] = {}
    if project_ids:
        for f in db.scalars(
            select(EvidenceFile)
            .where(EvidenceFile.project_id.in_(project_ids))
            .order_by(EvidenceFile.created_at)
        ):
            out.setdefault(f.project_id, []).append(f)
    return out


@router.get("")
def list_projects(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    projects = list(
        db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc()))
    )
    names, files = _names(db, user, projects), _files(db, [p.id for p in projects])
    return [project_out(p, names, files.get(p.id, [])) for p in projects]


class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=6000)
    repo_url: str | None = Field(default=None, max_length=300)
    demo_url: str | None = Field(default=None, max_length=500)
    status: Literal["idea", "in_progress", "completed"] = "in_progress"
    started_on: date | None = None
    completed_on: date | None = None
    skill_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)
    outcomes: str = Field(default="", max_length=4000)
    roadmap_task_id: uuid.UUID | None = None

    @field_validator("repo_url")
    @classmethod
    def _repo(cls, v: str | None) -> str | None:
        return check_github_repo(v) if v and v.strip() else None

    @field_validator("demo_url")
    @classmethod
    def _demo(cls, v: str | None) -> str | None:
        return check_url(v) if v and v.strip() else None


def _apply(db: Session, user: User, project: Project, body: ProjectIn) -> None:
    project.title = body.title.strip()
    project.description = body.description.strip()
    project.repo_url, project.demo_url = body.repo_url, body.demo_url
    project.status = body.status
    project.started_on = body.started_on
    project.outcomes = body.outcomes.strip()
    if body.status == "completed":
        project.completed_on = body.completed_on or project.completed_on or datetime.now(UTC).date()
    else:
        project.completed_on = None
    if project.started_on and project.completed_on and project.completed_on < project.started_on:
        raise HTTPException(status_code=422, detail="The completion date cannot be before the start date.")
    project.skill_ids = list(dict.fromkeys(str(get_skill(db, user, s).id) for s in body.skill_ids))
    project.roadmap_task_id = (
        get_owned(db, RoadmapTask, body.roadmap_task_id, user, "Task").id if body.roadmap_task_id else None
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    count = db.scalar(select(func.count()).select_from(Project).where(Project.user_id == user.id)) or 0
    if count >= get_settings().max_projects_per_user:
        raise HTTPException(status_code=409, detail="You have reached the maximum number of projects.")
    project = Project(user_id=user.id, title=body.title)
    _apply(db, user, project, body)
    db.add(project)
    db.commit()
    return project_out(project, _names(db, user, [project]), [])


@router.get("/{project_id}")
def get_project(
    project_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    project = get_owned(db, Project, project_id, user, "Project")
    return project_out(project, _names(db, user, [project]), _files(db, [project.id]).get(project.id, []))


@router.put("/{project_id}")
def update_project(
    project_id: uuid.UUID,
    body: ProjectIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    project = get_owned(db, Project, project_id, user, "Project")
    _apply(db, user, project, body)
    db.commit()
    return project_out(project, _names(db, user, [project]), _files(db, [project.id]).get(project.id, []))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.delete(get_owned(db, Project, project_id, user, "Project"))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/files", status_code=status.HTTP_201_CREATED)
async def upload_file(
    project_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Upload one evidence file as the raw request body; the URL-encoded name travels in X-Filename."""
    enforce(request, "upload", limit=30, window_seconds=3600, subject=str(user.id))
    project = get_owned(db, Project, project_id, user, "Project")
    s = get_settings()
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > s.max_upload_bytes:
            raise HTTPException(
                status_code=413, detail=f"Files can be at most {s.max_upload_bytes // (1024 * 1024)} MB."
            )
    try:
        name, content_type = uploads.validate(unquote(request.headers.get("x-filename", "")), bytes(data))
    except uploads.UploadRejected as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    count, used = db.execute(
        select(func.count(), func.coalesce(func.sum(EvidenceFile.size_bytes), 0)).where(
            EvidenceFile.user_id == user.id
        )
    ).one()
    if count >= s.max_files_per_user or used + len(data) > s.max_storage_bytes_per_user:
        raise HTTPException(status_code=409, detail="Your evidence storage is full. Delete some files first.")
    if s.max_total_storage_bytes:
        total = db.scalar(select(func.coalesce(func.sum(EvidenceFile.size_bytes), 0))) or 0
        if total + len(data) > s.max_total_storage_bytes:
            raise HTTPException(
                status_code=507, detail="This server's file storage is full. Try again later."
            )
    record = EvidenceFile(
        user_id=user.id,
        project_id=project.id,
        filename=name,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        data=bytes(data),
    )
    db.add(record)
    project.updated_at = datetime.now(UTC)
    db.commit()
    return file_out(record)


@router.get("/{project_id}/files/{file_id}")
def download_file(
    project_id: uuid.UUID,
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record = db.scalar(
        select(EvidenceFile)
        .where(
            EvidenceFile.id == file_id, EvidenceFile.project_id == project_id, EvidenceFile.user_id == user.id
        )
        .options(undefer(EvidenceFile.data))
    )
    if record is None:
        raise not_found("File")
    return Response(
        content=record.data,
        media_type=record.content_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(record.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{project_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    project_id: uuid.UUID,
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record = db.scalar(
        select(EvidenceFile).where(
            EvidenceFile.id == file_id, EvidenceFile.project_id == project_id, EvidenceFile.user_id == user.id
        )
    )
    if record is None:
        raise not_found("File")
    db.delete(record)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class SummaryIn(BaseModel):
    use_ai: bool = False


@router.post("/summary")
def portfolio_summary(
    body: SummaryIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if body.use_ai:
        enforce(request, "ai", limit=20, window_seconds=600, subject=str(user.id))
    projects = list(
        db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc()))
    )
    if not projects:
        raise HTTPException(status_code=409, detail="Add at least one project first.")
    names = _names(db, user, projects)
    listing = [project_out(p, names) for p in projects]
    result = ai_tasks.portfolio_summary(db, user.id, user.full_name, listing, body.use_ai)
    db.commit()
    return result
