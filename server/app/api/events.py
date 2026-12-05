from __future__ import annotations

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import (
    AuthContext,
    DeviceContext,
    get_auth_context,
    get_device_context,
    require_csrf,
)
from app.api.schemas import (
    AcknowledgementOut,
    EventReportRequest,
    ForwardOut,
    ForwardRequest,
    NotificationEventOut,
    NotificationStatusOut,
)
from app.db.session import get_db
from app.services.events import (
    acknowledge_notification,
    forward_notification,
    get_notification_status,
    report_device_event,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["Events"])


@router.post("/{notification_id}/acknowledge", response_model=AcknowledgementOut)
def acknowledge_endpoint(
    notification_id: int,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> AcknowledgementOut:
    return acknowledge_notification(
        db,
        notification_id=notification_id,
        teacher=auth.user,
        idempotency_key=idempotency_key,
    )


@router.post("/{notification_id}/forward", response_model=ForwardOut)
def forward_endpoint(
    notification_id: int,
    payload: ForwardRequest | None = None,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> ForwardOut:
    return forward_notification(
        db,
        notification_id=notification_id,
        teacher=auth.user,
        idempotency_key=idempotency_key,
        note=payload.note if payload else None,
    )


@router.get("/{notification_id}/status", response_model=NotificationStatusOut)
def notification_status_endpoint(
    notification_id: int,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> NotificationStatusOut:
    return get_notification_status(
        db,
        notification_id=notification_id,
        user=auth.user,
    )


@router.post(
    "/{notification_id}/events",
    response_model=NotificationEventOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def report_event_endpoint(
    notification_id: int,
    payload: EventReportRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    device: DeviceContext = Depends(get_device_context),
    db: DbSession = Depends(get_db),
) -> NotificationEventOut:
    return report_device_event(
        db,
        notification_id=notification_id,
        payload=payload,
        device=device.device,
        idempotency_key=idempotency_key,
    )
