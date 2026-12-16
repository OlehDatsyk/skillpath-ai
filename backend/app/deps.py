"""Request dependencies: authentication, admin checks and owner-scoped lookups.

Every learner-owned object is loaded with ``get_owned``, which filters by the current user's id as well as the
object's id: an id that belongs to someone else yields the same 404 as an id that does not exist (IDOR
protection).
"""

from __future__ import annotations

import uuid
from typing import Any, TypeVar

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Role, User
from app.security import decode_token

_bearer = HTTPBearer(auto_error=False)
T = TypeVar("T")


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        payload = decode_token(credentials.credentials, "access")
        user_id = uuid.UUID(str(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise _unauthorized("Invalid or expired token") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active or payload.get("tv") != user.token_version:
        raise _unauthorized("Invalid or expired token")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="This action requires an administrator."
        )
    return user


def not_found(kind: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} not found")


def get_owned[T](
    db: Session, model: type[T], object_id: Any, user: User, kind: str, *, lock: bool = False
) -> T:
    """Load a row owned by ``user`` or raise 404. Never returns another learner's object."""
    query = select(model).where(
        model.id == object_id,  # type: ignore[attr-defined]
        model.user_id == user.id,  # type: ignore[attr-defined]
    )
    if lock:
        query = query.with_for_update()
    obj: Any = db.scalar(query)
    if obj is None:
        raise not_found(kind)
    return obj
