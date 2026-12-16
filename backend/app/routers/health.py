"""Liveness/readiness probes and public, non-secret server metadata."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import __version__
from app.ai.providers import provider_status
from app.config import get_settings
from app.db import get_db
from app.models import (
    EXPERIENCE_LEVELS,
    EXPLANATION_LEVELS,
    LEARNING_FORMATS,
    LEVELS,
    TASK_KINDS,
    CareerRole,
    Skill,
)

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@router.get("/health/ready")
def readiness(db: Session = Depends(get_db)) -> JSONResponse:
    checks: dict[str, Any] = {}
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {type(exc).__name__}"
        return JSONResponse({"status": "unavailable", "checks": checks}, status_code=503)
    healthy = True
    try:
        checks["migration"] = db.scalar(text("SELECT version_num FROM alembic_version"))
        checks["catalog"] = {
            "skills": db.scalar(select(func.count()).select_from(Skill).where(Skill.owner_user_id.is_(None))),
            "roles": db.scalar(
                select(func.count()).select_from(CareerRole).where(CareerRole.owner_user_id.is_(None))
            ),
        }
    except Exception:
        db.rollback()
        checks["migration"] = "missing"
        healthy = False
    ai = provider_status()
    checks["ai"] = {"configured": ai["configured"], "provider": ai["provider"]}
    db.rollback()
    return JSONResponse(
        {"status": "ok" if healthy else "degraded", "version": __version__, "checks": checks},
        status_code=200 if healthy else 503,
    )


@router.get("/meta")
def meta() -> dict[str, Any]:
    s = get_settings()
    ai = provider_status()
    return {
        "name": s.app_name,
        "version": __version__,
        "registration_enabled": s.registration_enabled,
        "levels": LEVELS,
        "experience_levels": EXPERIENCE_LEVELS,
        "formats": LEARNING_FORMATS,
        "explanation_levels": EXPLANATION_LEVELS,
        "task_kinds": TASK_KINDS,
        "ai": {
            "configured": ai["configured"],
            "provider": ai["provider"],
            "model": ai["model"],
            "message": ai["message"],
            "requests_per_day": s.ai_requests_per_day_per_user,
        },
        "limits": {
            "max_upload_bytes": s.max_upload_bytes,
            "max_files_per_user": s.max_files_per_user,
            "upload_types": ["png", "jpg", "webp", "pdf", "txt", "md"],
        },
    }
