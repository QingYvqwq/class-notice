from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models import SyncChange, SyncCursor


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def record_change(
    db: DbSession,
    *,
    class_id: int,
    entity_type: str,
    entity_id: int,
    operation: str,
    notification_version: int | None = None,
) -> SyncChange:
    change = SyncChange(
        class_id=class_id,
        entity_type=entity_type,
        entity_id=entity_id,
        notification_version=notification_version,
        operation=operation,
    )
    db.add(change)
    db.flush()
    return change


def set_cursor(db: DbSession, *, device_id: int, class_id: int, cursor: int) -> SyncCursor:
    state = db.scalar(select(SyncCursor).where(SyncCursor.device_id == device_id))
    if state is None:
        state = SyncCursor(device_id=device_id, class_id=class_id, cursor=cursor)
        db.add(state)
    else:
        state.class_id = class_id
        state.cursor = max(state.cursor, cursor)
    db.commit()
    return state


def latest_cursor(db: DbSession, class_id: int) -> int:
    value = db.scalar(select(func.max(SyncChange.id)).where(SyncChange.class_id == class_id))
    return int(value or 0)
