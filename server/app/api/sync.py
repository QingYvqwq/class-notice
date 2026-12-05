from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.deps import DeviceContext, get_device_context
from app.api.schemas import (
    NotificationPage,
    PageMeta,
    SyncAckRequest,
    SyncChangeOut,
    SyncChangesResponse,
    SyncStateOut,
)
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import Notification, SyncChange, SyncCursor
from app.services.auth import as_utc
from app.services.notifications import _notification_payload
from app.services.sync import latest_cursor, set_cursor

router = APIRouter(prefix="/api/v1/sync", tags=["Sync"])


def _page_notifications(
    db: DbSession,
    *,
    class_id: int,
    active_only: bool,
    cursor: int | None,
    limit: int,
) -> NotificationPage:
    statement = (
        select(Notification)
        .where(Notification.class_id == class_id)
        .order_by(Notification.id)
        .limit(limit + 1)
    )
    if active_only:
        statement = statement.where(
            Notification.status.in_(["published", "delivered", "confirmed"])
        )
    else:
        statement = statement.where(Notification.status != "draft")
    if cursor is not None:
        statement = statement.where(Notification.id > cursor)
    rows = db.scalars(statement).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return NotificationPage(
        items=[_notification_payload(db, row) for row in page_rows],
        page=PageMeta(
            next_cursor=str(page_rows[-1].id) if has_more and page_rows else None,
            has_more=has_more,
        ),
    )


@router.get("/active", response_model=NotificationPage)
def sync_active(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
) -> NotificationPage:
    parsed = int(cursor) if cursor and cursor.isdigit() else None
    return _page_notifications(
        db,
        class_id=device.device.class_id or 0,
        active_only=True,
        cursor=parsed,
        limit=limit,
    )


@router.get("/history", response_model=NotificationPage)
def sync_history(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
) -> NotificationPage:
    parsed = int(cursor) if cursor and cursor.isdigit() else None
    return _page_notifications(
        db,
        class_id=device.device.class_id or 0,
        active_only=False,
        cursor=parsed,
        limit=limit,
    )


@router.get("/changes", response_model=SyncChangesResponse)
def sync_changes(
    since_cursor: int = Query(ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
) -> SyncChangesResponse:
    rows = db.scalars(
        select(SyncChange)
        .where(SyncChange.class_id == device.device.class_id, SyncChange.id > since_cursor)
        .order_by(SyncChange.id)
        .limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = page_rows[-1].id if page_rows else since_cursor
    return SyncChangesResponse(
        changes=[
            SyncChangeOut(
                cursor=row.id,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                notification_version=row.notification_version,
                operation=row.operation,
                occurred_at=row.occurred_at.isoformat(),
            )
            for row in page_rows
        ],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/ack", status_code=status.HTTP_204_NO_CONTENT)
def sync_ack(
    payload: SyncAckRequest,
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
) -> None:
    set_cursor(
        db,
        device_id=device.device.id,
        class_id=device.device.class_id or 0,
        cursor=payload.cursor,
    )


@router.get("/state", response_model=SyncStateOut)
def sync_state(
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SyncStateOut:
    state = db.scalar(select(SyncCursor).where(SyncCursor.device_id == device.device.id))
    now = datetime.now(timezone.utc)
    last_seen = as_utc(device.device.last_seen_at)
    online = bool(
        last_seen and (now - last_seen).total_seconds() <= settings.offline_after_seconds
    )
    return SyncStateOut(
        class_id=device.device.class_id or 0,
        cursor=latest_cursor(db, device.device.class_id or 0),
        last_sync_at=state.updated_at.isoformat() if state else None,
        server_time=now.isoformat(),
        device_online=online,
        heartbeat_interval_seconds=settings.heartbeat_interval_seconds,
        offline_after_seconds=settings.offline_after_seconds,
        missed_heartbeats_threshold=settings.missed_heartbeats_threshold,
    )
