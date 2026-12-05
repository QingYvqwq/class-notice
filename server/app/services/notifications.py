from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import (
    NotificationCreateRequest,
    NotificationOut,
    NotificationPage,
    NotificationRevisionOut,
    NotificationRevisionPage,
    NotificationUpdateRequest,
    PageMeta,
    PublishRequest,
    RevokeRequest,
)
from app.core.audit import add_audit
from app.core.config import Settings
from app.core.errors import AppError
from app.api.schemas import AttachmentOut
from app.models import ClassroomClass, Notification, NotificationAttachment, NotificationRevision, User
from app.realtime.manager import manager
from app.services.sync import record_change
from app.services.auth import as_utc, user_role_codes
from app.services.classes import accessible_class_ids, can_access_class

DISPLAY_SECONDS = {"normal": 120, "important": 300, "urgent": 300}
DEFAULT_VALIDITY_HOURS = {"normal": 24, "important": 72, "urgent": 168}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value: str, field: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"{field} 不是合法的 ISO 8601 时间", 422) from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def _ensure_notification_access(
    db: DbSession, user: User, notification: Notification, *, allow_draft: bool = True
) -> None:
    if not can_access_class(db, user, notification.class_id):
        raise AppError("FORBIDDEN", "无权访问该通知", status_code=403)
    if notification.status == "draft" and not allow_draft:
        raise AppError("FORBIDDEN", "无权访问草稿", status_code=403)
    if notification.status == "draft":
        roles = set(user_role_codes(db, user.id))
        if notification.created_by != user.id and "system_admin" not in roles:
            raise AppError("FORBIDDEN", "无权访问他人草稿", status_code=403)


def _validate_validity(
    *,
    priority: str,
    valid_from: str | None,
    valid_until: str | None,
    settings: Settings,
) -> tuple[datetime, datetime]:
    now = _utcnow()
    start = _parse_datetime(valid_from, "valid_from") if valid_from else now
    if valid_until:
        if settings.max_notification_validity_hours is None:
            raise AppError(
                "VALIDITY_POLICY_NOT_CONFIGURED",
                "通知最大有效期尚未配置，暂时不能自定义有效期",
                status_code=503,
            )
        end = _parse_datetime(valid_until, "valid_until")
        if end <= start:
            raise AppError("VALIDATION_ERROR", "valid_until 必须晚于 valid_from", 422)
        if end - start > timedelta(hours=settings.max_notification_validity_hours):
            raise AppError("VALIDATION_ERROR", "有效期超过系统最大期限", 422)
        return start, end
    return start, start + timedelta(hours=DEFAULT_VALIDITY_HOURS[priority])


def _notification_payload(db: DbSession, notification: Notification) -> NotificationOut:
    attachments = db.scalars(
        select(NotificationAttachment).where(
            NotificationAttachment.notification_id == notification.id,
            NotificationAttachment.notification_version == notification.current_version,
            NotificationAttachment.status == "ready",
        )
    ).all()
    return NotificationOut(
        id=notification.id,
        class_id=notification.class_id,
        school_id=notification.school_id,
        grade_id=notification.grade_id,
        title=notification.title,
        body=notification.body,
        category=notification.category,  # type: ignore[arg-type]
        priority=notification.priority,  # type: ignore[arg-type]
        status=notification.status,  # type: ignore[arg-type]
        version=notification.current_version,
        display_duration_seconds=notification.display_duration_seconds,
        published_at=notification.published_at.isoformat() if notification.published_at else None,
        scheduled_for=notification.scheduled_for.isoformat() if notification.scheduled_for else None,
        revoked_at=notification.revoked_at.isoformat() if notification.revoked_at else None,
        valid_from=notification.valid_from.isoformat(),
        valid_until=notification.valid_until.isoformat(),
        created_by=notification.created_by,
        created_at=notification.created_at.isoformat(),
        updated_at=notification.updated_at.isoformat(),
        lock_version=notification.lock_version,
        attachments=[
            AttachmentOut(
                id=item.id,
                notification_id=item.notification_id,
                notification_version=item.notification_version,
                original_filename=item.original_filename,
                content_type=item.content_type,
                size_bytes=item.size_bytes,
                sha256=item.sha256,
                width=item.width,
                height=item.height,
                status=item.status,  # type: ignore[arg-type]
                created_at=item.created_at.isoformat(),
            )
            for item in attachments
        ],
    )


def _revision_payload(revision: NotificationRevision) -> NotificationRevisionOut:
    return NotificationRevisionOut(
        id=revision.id,
        notification_id=revision.notification_id,
        version=revision.version,
        title=revision.title,
        body=revision.body,
        category=revision.category,  # type: ignore[arg-type]
        priority=revision.priority,  # type: ignore[arg-type]
        created_by=revision.created_by,
        created_at=revision.created_at.isoformat(),
        change_summary=revision.change_summary,
    )


def _new_revision(
    db: DbSession,
    notification: Notification,
    *,
    created_by: int,
    change_summary: str | None = None,
) -> None:
    db.add(
        NotificationRevision(
            notification_id=notification.id,
            version=notification.current_version,
            title=notification.title,
            body=notification.body,
            category=notification.category,
            priority=notification.priority,
            created_by=created_by,
            change_summary=change_summary,
        )
    )


def create_notification(
    db: DbSession,
    *,
    user: User,
    payload: NotificationCreateRequest,
    settings: Settings,
) -> NotificationOut:
    classroom = db.get(ClassroomClass, payload.class_id)
    if classroom is None:
        raise AppError("NOT_FOUND", "班级不存在", status_code=404)
    if not can_access_class(db, user, classroom.id):
        raise AppError("FORBIDDEN", "无权向该班级发布通知", status_code=403)
    valid_from, valid_until = _validate_validity(
        priority=payload.priority,
        valid_from=payload.valid_from,
        valid_until=payload.valid_until,
        settings=settings,
    )
    notification = Notification(
        class_id=classroom.id,
        school_id=classroom.school_id,
        grade_id=classroom.grade_id,
        created_by=user.id,
        title=payload.title,
        body=payload.body,
        category=payload.category,
        priority=payload.priority,
        status="draft",
        display_duration_seconds=DISPLAY_SECONDS[payload.priority],
        valid_from=valid_from,
        valid_until=valid_until,
        current_version=1,
        lock_version=0,
    )
    db.add(notification)
    db.flush()
    _new_revision(db, notification, created_by=user.id, change_summary="创建草稿")
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="notification.create",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=classroom.id,
    )
    db.commit()
    return _notification_payload(db, notification)


def list_notifications(
    db: DbSession,
    *,
    user: User,
    cursor: int | None = None,
    limit: int = 20,
    class_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
    include_revoked: bool = False,
) -> NotificationPage:
    allowed = accessible_class_ids(db, user)
    statement = select(Notification).order_by(Notification.id).limit(limit + 1)
    if allowed is not None:
        statement = statement.where(Notification.class_id.in_(allowed))
    if class_id is not None:
        if allowed is not None and class_id not in allowed:
            raise AppError("FORBIDDEN", "无权查看该班级通知", status_code=403)
        statement = statement.where(Notification.class_id == class_id)
    if cursor is not None:
        statement = statement.where(Notification.id > cursor)
    if status is not None:
        statement = statement.where(Notification.status == status)
    if priority is not None:
        statement = statement.where(Notification.priority == priority)
    if not include_revoked:
        statement = statement.where(Notification.status != "revoked")
    roles = set(user_role_codes(db, user.id))
    if "system_admin" not in roles:
        statement = statement.where(
            or_(Notification.status != "draft", Notification.created_by == user.id)
        )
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


def get_notification(db: DbSession, *, user: User, notification_id: int) -> NotificationOut:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    _ensure_notification_access(db, user, notification)
    return _notification_payload(db, notification)


def update_notification(
    db: DbSession,
    *,
    user: User,
    notification_id: int,
    payload: NotificationUpdateRequest,
    settings: Settings,
) -> NotificationOut:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    if notification.created_by != user.id:
        raise AppError("FORBIDDEN", "只有发布者可以修改通知", status_code=403)
    if notification.status == "revoked":
        raise AppError("CONFLICT", "已撤销通知不能修改", status_code=409)

    if payload.title is not None:
        notification.title = payload.title
    if payload.body is not None:
        notification.body = payload.body
    if payload.category is not None:
        notification.category = payload.category
    if payload.priority is not None:
        notification.priority = payload.priority
        notification.display_duration_seconds = DISPLAY_SECONDS[payload.priority]
        if payload.valid_until is None:
            notification.valid_until = notification.valid_from + timedelta(
                hours=DEFAULT_VALIDITY_HOURS[payload.priority]
            )
    if payload.valid_from is not None or payload.valid_until is not None:
        valid_from, valid_until = _validate_validity(
            priority=notification.priority,
            valid_from=payload.valid_from or notification.valid_from.isoformat(),
            valid_until=payload.valid_until or notification.valid_until.isoformat(),
            settings=settings,
        )
        notification.valid_from = valid_from
        notification.valid_until = valid_until
    notification.current_version += 1
    notification.lock_version += 1
    if notification.status in ("published", "delivered", "confirmed"):
        notification.status = "published"
    _new_revision(
        db,
        notification,
        created_by=user.id,
        change_summary=payload.change_summary or "修改通知",
    )
    change = record_change(
        db,
        class_id=notification.class_id,
        entity_type="notification",
        entity_id=notification.id,
        operation="upsert",
        notification_version=notification.current_version,
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="notification.update",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"version": notification.current_version},
    )
    db.commit()
    manager.broadcast_sync(
        "notification.updated",
        notification.class_id,
        {"notification_id": notification.id, "notification_version": notification.current_version},
        change.id,
    )
    return _notification_payload(db, notification)


def publish_notification(
    db: DbSession,
    *,
    user: User,
    notification_id: int,
    payload: PublishRequest,
) -> NotificationOut:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    if notification.created_by != user.id:
        raise AppError("FORBIDDEN", "只有发布者可以发布通知", status_code=403)
    if notification.status != "draft":
        raise AppError("CONFLICT", "通知不是草稿状态", status_code=409)

    now = _utcnow()
    scheduled = _parse_datetime(payload.publish_at, "publish_at") if payload.publish_at else now
    notification.scheduled_for = scheduled if scheduled > now else None
    change = None
    if scheduled > now:
        notification.status = "draft"
    else:
        notification.status = "published"
        notification.published_at = now
        change = record_change(
            db,
            class_id=notification.class_id,
            entity_type="notification",
            entity_id=notification.id,
            operation="upsert",
            notification_version=notification.current_version,
        )
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="notification.publish",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"scheduled_for": notification.scheduled_for.isoformat() if notification.scheduled_for else None},
    )
    db.commit()
    if change is not None:
        manager.broadcast_sync(
            "notification.published",
            notification.class_id,
            {"notification_id": notification.id, "notification_version": notification.current_version},
            change.id,
        )
    return _notification_payload(db, notification)


def _can_revoke(db: DbSession, user: User, notification: Notification) -> bool:
    roles = set(user_role_codes(db, user.id))
    if notification.created_by == user.id:
        return True
    if "system_admin" in roles:
        return True
    if roles.intersection({"school_admin", "grade_admin"}) and can_access_class(
        db, user, notification.class_id
    ):
        return True
    return False


def revoke_notification(
    db: DbSession,
    *,
    user: User,
    notification_id: int,
    payload: RevokeRequest,
) -> NotificationOut:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    if not _can_revoke(db, user, notification):
        raise AppError("FORBIDDEN", "无权撤销该通知", status_code=403)
    if notification.status == "revoked":
        return _notification_payload(db, notification)
    now = _utcnow()
    notification.status = "revoked"
    notification.revoked_at = now
    notification.revoked_by = user.id
    notification.scheduled_for = None
    change = record_change(
        db,
        class_id=notification.class_id,
        entity_type="notification",
        entity_id=notification.id,
        operation="revoke",
        notification_version=notification.current_version,
    )
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="notification.revoke",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"reason": payload.reason} if payload.reason else None,
    )
    db.commit()
    manager.broadcast_sync(
        "notification.revoked",
        notification.class_id,
        {"notification_id": notification.id, "notification_version": notification.current_version},
        change.id,
    )
    return _notification_payload(db, notification)


def get_notification_history(
    db: DbSession,
    *,
    user: User,
    notification_id: int,
    cursor: int | None = None,
    limit: int = 20,
) -> NotificationRevisionPage:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    _ensure_notification_access(db, user, notification)
    statement = (
        select(NotificationRevision)
        .where(NotificationRevision.notification_id == notification_id)
        .order_by(NotificationRevision.version)
        .limit(limit + 1)
    )
    if cursor is not None:
        statement = statement.where(NotificationRevision.id > cursor)
    rows = db.scalars(statement).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return NotificationRevisionPage(
        items=[_revision_payload(row) for row in page_rows],
        page=PageMeta(
            next_cursor=str(page_rows[-1].id) if has_more and page_rows else None,
            has_more=has_more,
        ),
    )


def publish_due_notifications(db: DbSession, now: datetime | None = None) -> int:
    current = now or _utcnow()
    rows = db.scalars(
        select(Notification).where(
            Notification.status == "draft",
            Notification.scheduled_for.is_not(None),
            Notification.scheduled_for <= current,
        )
    ).all()
    changes = []
    for notification in rows:
        notification.status = "published"
        notification.published_at = as_utc(notification.scheduled_for) or current
        notification.scheduled_for = None
        changes.append(
            (
                notification,
                record_change(
                    db,
                    class_id=notification.class_id,
                    entity_type="notification",
                    entity_id=notification.id,
                    operation="upsert",
                    notification_version=notification.current_version,
                ),
            )
        )
    if rows:
        db.commit()
        for notification, change in changes:
            manager.broadcast_sync(
                "notification.published",
                notification.class_id,
                {"notification_id": notification.id, "notification_version": notification.current_version},
                change.id,
            )
    return len(rows)
