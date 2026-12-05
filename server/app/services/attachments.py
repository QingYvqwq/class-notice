from __future__ import annotations

import hashlib
import os
import struct
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import AttachmentOut
from app.core.audit import add_audit
from app.core.config import Settings
from app.core.errors import AppError
from app.models import Notification, NotificationAttachment, User
from app.services.auth import user_role_codes
from app.services.classes import can_access_class


def _validate_image(data: bytes, allowed_formats: set[str]) -> tuple[str, str, str, int | None, int | None]:
    """Validate image by signature and basic dimensions.

    This is a real content check, not extension/MIME trust. A full decoder
    can replace this once the final image format policy is confirmed.
    """
    if data.startswith(b"\x89PNG\r\n\x1a\n") and "PNG" in allowed_formats:
        if len(data) < 24:
            raise AppError("INVALID_IMAGE", "PNG 文件不完整", status_code=415)
        width, height = struct.unpack(">II", data[16:24])
        return "PNG", "image/png", "png", width, height
    if data.startswith(b"\xff\xd8\xff") and "JPEG" in allowed_formats:
        width = height = None
        pos = 2
        while pos + 9 < len(data):
            if data[pos] != 0xFF:
                pos += 1
                continue
            marker = data[pos + 1]
            if marker in (0xD8, 0xD9):
                pos += 2
                continue
            if pos + 4 > len(data):
                break
            length = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                if pos + 9 <= len(data):
                    height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
                break
            pos += 2 + length
        return "JPEG", "image/jpeg", "jpg", width, height
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP" and "WEBP" in allowed_formats:
        width = height = None
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
        return "WEBP", "image/webp", "webp", width, height
    raise AppError("UNSUPPORTED_IMAGE", "不支持的图片内容或格式", status_code=415)


def _attachment_payload(attachment: NotificationAttachment) -> AttachmentOut:
    return AttachmentOut(
        id=attachment.id,
        notification_id=attachment.notification_id,
        notification_version=attachment.notification_version,
        original_filename=attachment.original_filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        sha256=attachment.sha256,
        width=attachment.width,
        height=attachment.height,
        status=attachment.status,  # type: ignore[arg-type]
        created_at=attachment.created_at.isoformat(),
    )


def _get_notification_for_attachment(db: DbSession, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise AppError("NOT_FOUND", "通知不存在", status_code=404)
    if not can_access_class(db, user, notification.class_id):
        raise AppError("FORBIDDEN", "无权访问该通知附件", status_code=403)
    if notification.status == "draft":
        roles = set(user_role_codes(db, user.id))
        if notification.created_by != user.id and "system_admin" not in roles:
            raise AppError("FORBIDDEN", "无权访问他人草稿附件", status_code=403)
    return notification


def upload_attachment(
    db: DbSession,
    *,
    user: User,
    notification_id: int,
    notification_version: int | None,
    filename: str | None,
    data: bytes,
    settings: Settings,
) -> AttachmentOut:
    notification = _get_notification_for_attachment(db, user, notification_id)
    if notification.created_by != user.id:
        raise AppError("FORBIDDEN", "只有发布者可以上传附件", status_code=403)
    if notification.status == "revoked":
        raise AppError("CONFLICT", "已撤销通知不能上传附件", status_code=409)
    version = notification_version or notification.current_version
    if version != notification.current_version:
        raise AppError("CONFLICT", "只能向当前通知版本上传附件", status_code=409)

    if len(data) > settings.attachment_max_file_bytes:
        raise AppError("FILE_TOO_LARGE", "单文件超过大小限制", status_code=413)
    count, total = db.execute(
        select(
            func.count(NotificationAttachment.id),
            func.coalesce(func.sum(NotificationAttachment.size_bytes), 0),
        ).where(
            NotificationAttachment.notification_id == notification.id,
            NotificationAttachment.status == "ready",
        )
    ).one()
    if count >= settings.attachment_max_files:
        raise AppError("TOO_MANY_FILES", "图片数量超过限制", status_code=413)
    if total + len(data) > settings.attachment_max_total_bytes:
        raise AppError("TOTAL_TOO_LARGE", "通知附件总量超过限制", status_code=413)

    allowed = {item.strip().upper() for item in settings.attachment_allowed_formats.split(",") if item.strip()}
    image_format, content_type, extension, width, height = _validate_image(data, allowed)
    storage_root = Path(settings.attachment_storage_dir).resolve()
    storage_root.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid.uuid4().hex}.{extension}"
    final_path = (storage_root / storage_key).resolve()
    if storage_root not in final_path.parents:
        raise AppError("INVALID_PATH", "附件路径不合法", status_code=400)
    temp_path = storage_root / f".upload-{uuid.uuid4().hex}"
    temp_path.write_bytes(data)
    os.replace(temp_path, final_path)

    attachment = NotificationAttachment(
        notification_id=notification.id,
        notification_version=version,
        storage_key=storage_key,
        original_filename=Path(filename or "image").name[:255],
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        width=width,
        height=height,
        status="ready",
        uploaded_by=user.id,
    )
    db.add(attachment)
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="attachment.upload",
        target_type="notification",
        target_id=notification.id,
        scope_type="class",
        scope_id=notification.class_id,
        after={"format": image_format, "size_bytes": len(data)},
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        final_path.unlink(missing_ok=True)
        raise
    return _attachment_payload(attachment)


def get_attachment(db: DbSession, *, user: User, attachment_id: int) -> tuple[NotificationAttachment, Path]:
    attachment = db.get(NotificationAttachment, attachment_id)
    if attachment is None or attachment.status != "ready":
        raise AppError("NOT_FOUND", "附件不存在", status_code=404)
    notification = _get_notification_for_attachment(db, user, attachment.notification_id)
    del notification
    from app.core.config import get_settings

    root = Path(get_settings().attachment_storage_dir).resolve()
    path = (root / attachment.storage_key).resolve()
    if root not in path.parents or not path.is_file():
        raise AppError("NOT_FOUND", "附件文件不存在", status_code=404)
    return attachment, path
