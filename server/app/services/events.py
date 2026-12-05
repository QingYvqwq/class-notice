from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import (
    AcknowledgementOut,
    EventReportRequest,
    ForwardOut,
    NotificationEventOut,
)
from app.core.audit import add_audit
from app.core.errors import AppError
from app.models import (
    ClassroomDevice,
    Notification,
    NotificationAcknowledgement,
    NotificationEvent,
    NotificationForward,
    User,
)
from app.services.auth import user_role_codes
from app.services.classes import can_access_class
from app.services.sync import record_change
from app.realtime.manager import manager


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", "occurred_at 不是合法的 ISO 8601 时间", 422) from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def _notification(db: DbSession, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    return notification


def _event_payload(event: NotificationEvent) -> NotificationEventOut:
    return NotificationEventOut(
        id=event.id,
        notification_id=event.notification_id,
        notification_version=event.notification_version,
        event_type=event.event_type,
        occurred_at=event.occurred_at.isoformat(),
        received_at=event.received_at.isoformat(),
        idempotency_key=event.idempotency_key,
    )


def _ack_payload(ack: NotificationAcknowledgement) -> AcknowledgementOut:
    return AcknowledgementOut(
        notification_id=ack.notification_id,
        notification_version=ack.notification_version,
        teacher_id=ack.teacher_id,
        confirmed_at=ack.confirmed_at.isoformat(),
    )


def _forward_payload(forward: NotificationForward) -> ForwardOut:
    return ForwardOut(
        notification_id=forward.notification_id,
        notification_version=forward.notification_version,
        teacher_id=forward.teacher_id,
        forwarded_at=forward.forwarded_at.isoformat(),
    )


def report_device_event(
    db: DbSession,
    *,
    notification_id: int,
    payload: EventReportRequest,
    device: ClassroomDevice,
    idempotency_key: str,
) -> NotificationEventOut:
    notification = _notification(db, notification_id)
    if notification.class_id != device.class_id:
        raise AppError("FORBIDDEN", "设备无权上报该通知", status_code=403)
    if notification.status not in ("published", "delivered", "confirmed"):
        raise AppError("CONFLICT", "当前通知状态不能上报事件", status_code=409)
    if notification.current_version != payload.notification_version:
        raise AppError("CONFLICT", "事件版本与当前通知版本不一致", status_code=409)

    existing = db.scalar(
        select(NotificationEvent).where(NotificationEvent.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if (
            existing.notification_id == notification_id
            and existing.notification_version == payload.notification_version
            and existing.event_type == payload.event_type
        ):
            return _event_payload(existing)
        raise AppError("CONFLICT", "幂等键已被其他事件使用", status_code=409)

    event = NotificationEvent(
        notification_id=notification.id,
        class_id=notification.class_id,
        notification_version=payload.notification_version,
        event_type=payload.event_type,
        actor_type="device",
        actor_id=device.id,
        device_id=device.id,
        occurred_at=_parse_time(payload.occurred_at),
        idempotency_key=idempotency_key,
    )
    db.add(event)
    db.flush()
    change = record_change(
        db,
        class_id=notification.class_id,
        entity_type="notification",
        entity_id=notification.id,
        operation="event",
        notification_version=notification.current_version,
    )
    if payload.event_type == "delivered" and notification.status == "published":
        notification.status = "delivered"
    db.commit()
    manager.broadcast_sync(
        f"notification.{payload.event_type}",
        notification.class_id,
        {"notification_id": notification.id, "notification_version": notification.current_version},
        change.id,
    )
    return _event_payload(event)


def acknowledge_notification(
    db: DbSession,
    *,
    notification_id: int,
    teacher: User,
    idempotency_key: str,
) -> AcknowledgementOut:
    notification = _notification(db, notification_id)
    if not can_access_class(db, teacher, notification.class_id):
        raise AppError("FORBIDDEN", "无权确认该通知", status_code=403)
    if notification.status not in ("published", "delivered"):
        if notification.status == "confirmed":
            existing = db.scalar(
                select(NotificationAcknowledgement).where(
                    NotificationAcknowledgement.notification_id == notification.id,
                    NotificationAcknowledgement.notification_version == notification.current_version,
                )
            )
            if existing is not None and existing.teacher_id == teacher.id:
                return _ack_payload(existing)
        raise AppError("CONFLICT", "当前通知状态不能确认", status_code=409)

    existing_event = db.scalar(
        select(NotificationEvent).where(NotificationEvent.idempotency_key == idempotency_key)
    )
    if existing_event is not None:
        ack = db.scalar(
            select(NotificationAcknowledgement).where(
                NotificationAcknowledgement.event_id == existing_event.id
            )
        )
        if ack is not None:
            return _ack_payload(ack)
        raise AppError("CONFLICT", "幂等键已被其他事件使用", status_code=409)

    existing_ack = db.scalar(
        select(NotificationAcknowledgement).where(
            NotificationAcknowledgement.notification_id == notification.id,
            NotificationAcknowledgement.notification_version == notification.current_version,
        )
    )
    if existing_ack is not None:
        raise AppError("CONFLICT", "该版本已被其他教师首次确认", status_code=409)

    event = NotificationEvent(
        notification_id=notification.id,
        class_id=notification.class_id,
        notification_version=notification.current_version,
        event_type="acknowledged",
        actor_type="teacher",
        actor_id=teacher.id,
        occurred_at=_utcnow(),
        idempotency_key=idempotency_key,
    )
    db.add(event)
    db.flush()
    ack = NotificationAcknowledgement(
        notification_id=notification.id,
        notification_version=notification.current_version,
        teacher_id=teacher.id,
        event_id=event.id,
    )
    db.add(ack)
    notification.status = "confirmed"
    change = record_change(
        db,
        class_id=notification.class_id,
        entity_type="notification",
        entity_id=notification.id,
        operation="event",
        notification_version=notification.current_version,
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=teacher.id,
        actor_role_codes=user_role_codes(db, teacher.id),
        action="notification.acknowledge",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"notification_version": notification.current_version},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("CONFLICT", "该版本已被其他教师首次确认", status_code=409) from exc
    manager.broadcast_sync(
        "notification.acknowledged",
        notification.class_id,
        {"notification_id": notification.id, "notification_version": notification.current_version},
        change.id,
    )
    return _ack_payload(ack)


def forward_notification(
    db: DbSession,
    *,
    notification_id: int,
    teacher: User,
    idempotency_key: str,
    note: str | None = None,
) -> ForwardOut:
    notification = _notification(db, notification_id)
    if not can_access_class(db, teacher, notification.class_id):
        raise AppError("FORBIDDEN", "无权转告该通知", status_code=403)
    ack = db.scalar(
        select(NotificationAcknowledgement).where(
            NotificationAcknowledgement.notification_id == notification.id,
            NotificationAcknowledgement.notification_version == notification.current_version,
        )
    )
    if ack is None or ack.teacher_id != teacher.id:
        raise AppError("FORBIDDEN", "只有该版本首次确认者可以转告", status_code=403)

    existing_event = db.scalar(
        select(NotificationEvent).where(NotificationEvent.idempotency_key == idempotency_key)
    )
    if existing_event is not None:
        forward = db.scalar(
            select(NotificationForward).where(NotificationForward.event_id == existing_event.id)
        )
        if forward is not None:
            return _forward_payload(forward)
        raise AppError("CONFLICT", "幂等键已被其他事件使用", status_code=409)

    event = NotificationEvent(
        notification_id=notification.id,
        class_id=notification.class_id,
        notification_version=notification.current_version,
        event_type="forwarded",
        actor_type="teacher",
        actor_id=teacher.id,
        occurred_at=_utcnow(),
        idempotency_key=idempotency_key,
        payload={"note": note} if note else None,
    )
    db.add(event)
    db.flush()
    forward = NotificationForward(
        notification_id=notification.id,
        notification_version=notification.current_version,
        teacher_id=teacher.id,
        event_id=event.id,
    )
    db.add(forward)
    change = record_change(
        db,
        class_id=notification.class_id,
        entity_type="notification",
        entity_id=notification.id,
        operation="event",
        notification_version=notification.current_version,
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=teacher.id,
        actor_role_codes=user_role_codes(db, teacher.id),
        action="notification.forward",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"notification_version": notification.current_version},
    )
    db.commit()
    manager.broadcast_sync(
        "notification.forwarded",
        notification.class_id,
        {"notification_id": notification.id, "notification_version": notification.current_version},
        change.id,
    )
    return _forward_payload(forward)
