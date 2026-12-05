from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.api.schemas import (
    NotificationCreateRequest,
    NotificationOut,
    NotificationPage,
    NotificationRevisionPage,
    NotificationUpdateRequest,
    PublishRequest,
    RevokeRequest,
)
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.services.notifications import (
    create_notification,
    get_notification,
    get_notification_history,
    list_notifications,
    publish_notification,
    revoke_notification,
    update_notification,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


def _cursor(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", "cursor 不合法", status_code=422) from exc


@router.get("", response_model=NotificationPage)
def list_notifications_endpoint(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    class_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    include_revoked: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> NotificationPage:
    return list_notifications(
        db,
        user=auth.user,
        cursor=_cursor(cursor),
        limit=limit,
        class_id=class_id,
        status=status_filter,
        priority=priority,
        include_revoked=include_revoked,
    )


@router.post("", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
def create_notification_endpoint(
    payload: NotificationCreateRequest,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> NotificationOut:
    return create_notification(db, user=auth.user, payload=payload, settings=settings)


@router.get("/{notification_id}", response_model=NotificationOut)
def get_notification_endpoint(
    notification_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> NotificationOut:
    return get_notification(db, user=auth.user, notification_id=notification_id)


@router.patch("/{notification_id}", response_model=NotificationOut)
def update_notification_endpoint(
    notification_id: int,
    payload: NotificationUpdateRequest,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> NotificationOut:
    return update_notification(
        db,
        user=auth.user,
        notification_id=notification_id,
        payload=payload,
        settings=settings,
    )


@router.post("/{notification_id}/publish", response_model=NotificationOut)
def publish_notification_endpoint(
    notification_id: int,
    payload: PublishRequest | None = None,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> NotificationOut:
    return publish_notification(
        db,
        user=auth.user,
        notification_id=notification_id,
        payload=payload or PublishRequest(),
    )


@router.post("/{notification_id}/revoke", response_model=NotificationOut)
def revoke_notification_endpoint(
    notification_id: int,
    payload: RevokeRequest | None = None,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> NotificationOut:
    return revoke_notification(
        db,
        user=auth.user,
        notification_id=notification_id,
        payload=payload or RevokeRequest(),
    )


@router.get("/{notification_id}/history", response_model=NotificationRevisionPage)
def notification_history_endpoint(
    notification_id: int,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> NotificationRevisionPage:
    return get_notification_history(
        db,
        user=auth.user,
        notification_id=notification_id,
        cursor=_cursor(cursor),
        limit=limit,
    )
