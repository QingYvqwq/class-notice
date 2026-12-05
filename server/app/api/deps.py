from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models import ClassroomDevice, DeviceCredential, Session, User, UserRole, Role
from app.services.auth import as_utc, hash_token, utcnow
from app.realtime.manager import manager


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: Session
    source: str


@dataclass(frozen=True)
class DeviceContext:
    device: ClassroomDevice
    credential: DeviceCredential


def _extract_token(request: Request, settings: Settings) -> tuple[str | None, str | None]:
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip(), "bearer"
    cookie = request.cookies.get(settings.session_cookie_name)
    if cookie:
        return cookie, "cookie"
    return None, None


def get_auth_context(
    request: Request,
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    token, source = _extract_token(request, settings)
    if not token:
        raise AppError("UNAUTHORIZED", "未认证或会话失效", status_code=401)

    session = db.scalar(select(Session).where(Session.token_hash == hash_token(token)))
    if session is None or session.status != "active":
        raise AppError("UNAUTHORIZED", "未认证或会话失效", status_code=401)

    now = utcnow()
    expires_at = as_utc(session.expires_at)
    if expires_at is not None and expires_at <= now:
        session.status = "expired"
        db.commit()
        raise AppError("UNAUTHORIZED", "会话已过期", status_code=401)

    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        session.status = "revoked"
        session.revoked_at = now
        db.commit()
        raise AppError("UNAUTHORIZED", "账号不可用", status_code=401)

    session.last_seen_at = now
    db.commit()
    return AuthContext(user=user, session=session, source=source or "bearer")


def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    if auth.source == "cookie" and request.method not in ("GET", "HEAD", "OPTIONS"):
        cookie_token = request.cookies.get(settings.csrf_cookie_name)
        header_token = request.headers.get("X-CSRF-Token")
        if (
            not cookie_token
            or not header_token
            or not secrets.compare_digest(cookie_token, header_token)
        ):
            raise AppError("CSRF_FAILED", "CSRF 校验失败", status_code=403)
    return auth


def require_system_admin(
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> AuthContext:
    role = db.scalar(
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == auth.user.id,
            UserRole.revoked_at.is_(None),
            Role.code == "system_admin",
        )
    )
    if role is None:
        raise AppError("FORBIDDEN", "需要系统管理员权限", status_code=403)
    return auth


def require_system_admin_csrf(
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> AuthContext:
    role = db.scalar(
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == auth.user.id,
            UserRole.revoked_at.is_(None),
            Role.code == "system_admin",
        )
    )
    if role is None:
        raise AppError("FORBIDDEN", "需要系统管理员权限", status_code=403)
    return auth


def get_device_context(
    request: Request,
    db: DbSession = Depends(get_db),
) -> DeviceContext:
    authorization = request.headers.get("Authorization", "")
    if not authorization.lower().startswith("bearer "):
        raise AppError("UNAUTHORIZED", "设备未认证", status_code=401)
    token = authorization[7:].strip()
    credential = db.scalar(
        select(DeviceCredential).where(DeviceCredential.token_hash == hash_token(token))
    )
    if credential is None or credential.status != "active":
        raise AppError("UNAUTHORIZED", "设备凭证无效", status_code=401)
    now = utcnow()
    expires_at = as_utc(credential.expires_at)
    if expires_at is not None and expires_at <= now:
        credential.status = "expired"
        db.commit()
        raise AppError("UNAUTHORIZED", "设备凭证已过期", status_code=401)
    device = db.get(ClassroomDevice, credential.device_id)
    if device is None or device.status != "active" or device.class_id is None:
        raise AppError("UNAUTHORIZED", "设备不可用", status_code=401)
    credential.last_used_at = now
    was_online = device.is_online
    device.last_seen_at = now
    device.is_online = True
    db.commit()
    if not was_online and device.class_id is not None:
        manager.broadcast_sync(
            "device.online",
            device.class_id,
            {"device_id": device.id, "class_id": device.class_id},
        )
    return DeviceContext(device=device, credential=credential)
