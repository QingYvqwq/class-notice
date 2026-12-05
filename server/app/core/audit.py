from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import request_id_var
from app.models import AuditLog


def add_audit(
    db: Session,
    *,
    actor_type: str,
    actor_id: int | None,
    actor_role_codes: list[str] | None,
    action: str,
    target_type: str,
    target_id: int | None,
    result: str = "success",
    scope_type: str | None = None,
    scope_id: int | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_type=actor_type,
        actor_id=actor_id,
        actor_role_codes=actor_role_codes,
        action=action,
        target_type=target_type,
        target_id=target_id,
        result=result,
        scope_type=scope_type,
        scope_id=scope_id,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id_var.get(),
        before_json=before,
        after_json=after,
    )
    db.add(entry)
    return entry
