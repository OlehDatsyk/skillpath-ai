"""Audit trail for security-relevant events. Details are redacted; learning content is never recorded."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.services.log_redaction import redact


def record(
    db: Session,
    action: str,
    *,
    user_id: uuid.UUID | None = None,
    ip_address: str = "",
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditEvent(action=action, user_id=user_id, ip_address=ip_address[:64], details=redact(details or {}))
    )
