from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, require_system_admin
from app.api.schemas import AuditLogOut, AuditLogPage, PageMeta
from app.db.session import get_db
from app.models import AuditLog

router = APIRouter(prefix="/api/v1/admin/audit-logs", tags=["Admin"])


@router.get("", response_model=AuditLogPage)
def audit_logs(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    action: str | None = Query(default=None),
    actor_id: int | None = Query(default=None),
    _: AuthContext = Depends(require_system_admin),
    db: DbSession = Depends(get_db),
) -> AuditLogPage:
    statement = select(AuditLog).order_by(AuditLog.id).limit(limit + 1)
    if cursor and cursor.isdigit():
        statement = statement.where(AuditLog.id > int(cursor))
    if action:
        statement = statement.where(AuditLog.action == action)
    if actor_id is not None:
        statement = statement.where(AuditLog.actor_id == actor_id)
    rows = db.scalars(statement).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return AuditLogPage(
        items=[
            AuditLogOut(
                id=row.id,
                actor_type=row.actor_type,
                actor_id=row.actor_id,
                action=row.action,
                target_type=row.target_type,
                target_id=row.target_id,
                result=row.result,
                created_at=row.created_at.isoformat(),
            )
            for row in page_rows
        ],
        page=PageMeta(
            next_cursor=str(page_rows[-1].id) if has_more and page_rows else None,
            has_more=has_more,
        ),
    )
