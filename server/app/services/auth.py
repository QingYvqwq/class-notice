from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import (
    CurrentUser,
    RoleAssignmentOut,
    ScopeOut,
    SessionInfo,
)
from app.core.audit import add_audit
from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import get_login_limiter
from app.core.security import verify_password
from app.models import PermissionScope, Role, Session, User, UserRole


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def iso_utc(value: datetime | None) -> str | None:
    """Serialize as UTC with an explicit offset; SQLite returns naive datetimes."""
    normalized = as_utc(value)
    return normalized.isoformat() if normalized is not None else None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def user_role_codes(db: DbSession, user_id: int) -> list[str]:
    rows = db.execute(
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
    ).all()
    return [row[0] for row in rows]


def user_roles(db: DbSession, user_id: int) -> list[RoleAssignmentOut]:
    rows = db.execute(
        select(UserRole, Role)
        .join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
        .order_by(Role.code)
    ).all()
    result: list[RoleAssignmentOut] = []
    for user_role, role in rows:
        scopes = db.scalars(
            select(PermissionScope)
            .where(PermissionScope.user_role_id == user_role.id)
            .order_by(PermissionScope.id)
        ).all()
        result.append(
            RoleAssignmentOut(
                role_code=role.code,
                scopes=[
                    ScopeOut(
                        scope_type=scope.scope_type,  # type: ignore[arg-type]
                        school_id=scope.school_id,
                        grade_id=scope.grade_id,
                        class_id=scope.class_id,
                    )
                    for scope in scopes
                ],
            )
        )
    return result


def current_user_payload(db: DbSession, user: User) -> CurrentUser:
    return CurrentUser(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        status=user.status,  # type: ignore[arg-type]
        must_change_password=user.must_change_password,
        roles=user_roles(db, user.id),
    )


def session_payload(session: Session, current_session_id: int) -> SessionInfo:
    return SessionInfo(
        id=session.id,
        client_type=session.client_type,  # type: ignore[arg-type]
        created_at=session.created_at.isoformat(),
        last_seen_at=session.last_seen_at.isoformat() if session.last_seen_at else None,
        expires_at=session.expires_at.isoformat() if session.expires_at else None,
        current=session.id == current_session_id,
    )


@dataclass(frozen=True)
class LoginResult:
    user: User
    session: Session
    token: str
    csrf_token: str | None
    expires_at: datetime | None


def _is_expired(session: Session, now: datetime) -> bool:
    expires_at = as_utc(session.expires_at)
    return expires_at is not None and expires_at <= now


def login(
    db: DbSession,
    *,
    username: str,
    password: str,
    client_type: str,
    settings: Settings,
    ip: str | None,
    user_agent: str | None,
) -> LoginResult:
    username = username.strip()
    limiter = get_login_limiter(
        settings.login_rate_limit_attempts,
        settings.login_rate_limit_window_seconds,
    )
    limiter_key = f"{ip or '-'}:{username.lower()}"
    limiter.check(limiter_key)

    user = db.scalar(select(User).where(User.username == username))
    if user is None or user.status != "active" or not verify_password(user.password_hash, password):
        limiter.record_failure(limiter_key)
        raise AppError("INVALID_CREDENTIALS", "用户名或密码错误", status_code=401)

    limiter.reset(limiter_key)
    roles = user_role_codes(db, user.id)
    if client_type == "web_admin" and "system_admin" in roles:
        if settings.web_admin_session_ttl_minutes is None:
            raise AppError(
                "SESSION_POLICY_NOT_CONFIGURED",
                "WebUI 系统管理员会话期限尚未配置，无法登录",
                status_code=503,
            )

    now = utcnow()
    expires_at: datetime | None = None
    if client_type == "web_admin" and "system_admin" in roles:
        assert settings.web_admin_session_ttl_minutes is not None
        expires_at = now + timedelta(minutes=settings.web_admin_session_ttl_minutes)

    token = new_token()
    db_session = Session(
        user_id=user.id,
        token_hash=hash_token(token),
        client_type=client_type,
        status="active",
        last_seen_at=now,
        expires_at=expires_at,
        ip=ip,
        user_agent=user_agent,
    )
    db.add(db_session)
    user.last_login_at = now
    db.flush()
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=roles,
        action="auth.login",
        target_type="session",
        target_id=db_session.id,
        ip=ip,
        user_agent=user_agent,
        after={"client_type": client_type},
    )
    db.commit()
    csrf_token = new_csrf_token() if client_type == "web_admin" else None
    return LoginResult(
        user=user,
        session=db_session,
        token=token,
        csrf_token=csrf_token,
        expires_at=expires_at,
    )


def revoke_session(db: DbSession, session: Session) -> None:
    session.status = "revoked"
    session.revoked_at = utcnow()
    db.commit()


def revoke_user_sessions(db: DbSession, user_id: int, except_session_id: int | None = None) -> None:
    statement = update(Session).where(
        Session.user_id == user_id,
        Session.status == "active",
    )
    if except_session_id is not None:
        statement = statement.where(Session.id != except_session_id)
    db.execute(statement.values(status="revoked", revoked_at=utcnow()))
    db.commit()
