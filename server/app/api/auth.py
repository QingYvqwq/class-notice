from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.api.schemas import (
    CurrentUser,
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    SessionList,
)
from app.core.audit import add_audit
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models import Session, User
from app.services.auth import (
    current_user_payload,
    login,
    revoke_session,
    revoke_user_sessions,
    session_payload,
    user_role_codes,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


def _set_login_cookies(
    response: Response,
    settings: Settings,
    token: str,
    csrf_token: str | None,
    max_age: int | None,
) -> None:
    secure = settings.app_env == "production"
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    if csrf_token:
        response.set_cookie(
            key=settings.csrf_cookie_name,
            value=csrf_token,
            max_age=max_age,
            httponly=False,
            secure=secure,
            samesite="lax",
            path="/",
        )


def _clear_login_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.post("/login", response_model=LoginResponse)
def login_endpoint(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    result = login(
        db,
        username=payload.username,
        password=payload.password,
        client_type=payload.client_type,
        settings=settings,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    max_age = None
    if result.expires_at is not None:
        max_age = int((result.expires_at - result.session.created_at).total_seconds())
    if payload.client_type == "web_admin":
        _set_login_cookies(response, settings, result.token, result.csrf_token, max_age)

    user_payload = current_user_payload(db, result.user)
    return LoginResponse(
        user=user_payload,
        session=session_payload(result.session, result.session.id),
        access_token=result.token if payload.client_type == "desktop_teacher" else None,
        csrf_token=result.csrf_token,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_endpoint(
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    revoke_session(db, auth.session)
    add_audit(
        db,
        actor_type="user",
        actor_id=auth.user.id,
        actor_role_codes=user_role_codes(db, auth.user.id),
        action="auth.logout",
        target_type="session",
        target_id=auth.session.id,
    )
    db.commit()
    _clear_login_cookies(response, settings)


@router.get("/me", response_model=CurrentUser)
def me_endpoint(
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> CurrentUser:
    return current_user_payload(db, auth.user)


@router.get("/sessions", response_model=SessionList)
def sessions_endpoint(
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> SessionList:
    sessions = db.scalars(
        select(Session)
        .where(Session.user_id == auth.user.id, Session.status == "active")
        .order_by(Session.created_at.desc())
    ).all()
    return SessionList(
        items=[session_payload(item, auth.session.id) for item in sessions]
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session_endpoint(
    session_id: int,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    target = db.get(Session, session_id)
    if target is None or target.user_id != auth.user.id:
        raise AppError("NOT_FOUND", "会话不存在", status_code=404)
    if target.id == auth.session.id:
        revoke_session(db, target)
        add_audit(
            db,
            actor_type="user",
            actor_id=auth.user.id,
            actor_role_codes=user_role_codes(db, auth.user.id),
            action="auth.session.revoke",
            target_type="session",
            target_id=target.id,
        )
        db.commit()
        _clear_login_cookies(response, settings)
        return
    target.status = "revoked"
    target.revoked_at = datetime.now(timezone.utc)
    add_audit(
        db,
        actor_type="user",
        actor_id=auth.user.id,
        actor_role_codes=user_role_codes(db, auth.user.id),
        action="auth.session.revoke",
        target_type="session",
        target_id=target.id,
    )
    db.commit()


@router.patch("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password_endpoint(
    payload: PasswordChangeRequest,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> None:
    user = db.get(User, auth.user.id)
    if user is None or not verify_password(user.password_hash, payload.current_password):
        raise AppError("INVALID_CREDENTIALS", "当前密码不正确", status_code=400)
    user.password_hash = hash_password(payload.new_password)
    user.password_changed_at = datetime.now(timezone.utc)
    user.must_change_password = False
    revoke_user_sessions(db, user.id, except_session_id=auth.session.id)
    add_audit(
        db,
        actor_type="user",
        actor_id=user.id,
        actor_role_codes=user_role_codes(db, user.id),
        action="auth.password.change",
        target_type="user",
        target_id=user.id,
    )
    db.commit()
