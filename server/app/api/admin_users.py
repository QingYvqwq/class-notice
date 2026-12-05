from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session as DbSession

from app.api.deps import AuthContext, require_system_admin, require_system_admin_csrf
from app.core.audit import add_audit
from app.core.errors import AppError
from app.api.schemas import (
    PasswordResetResponse,
    RoleAssignmentList,
    TeacherCreateRequest,
    TeacherOut,
    TeacherPage,
    TeacherUpdateRequest,
)
from app.db.session import get_db
from app.models import User
from app.services.auth import revoke_user_sessions, user_role_codes
from app.services.users import (
    create_teacher,
    get_teacher,
    list_teachers,
    replace_roles,
    reset_password,
    update_teacher,
)

router = APIRouter(prefix="/api/v1/admin/users", tags=["Users", "Admin"])


@router.get("", response_model=TeacherPage)
def list_teachers_endpoint(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=100),
    _: AuthContext = Depends(require_system_admin),
    db: DbSession = Depends(get_db),
) -> TeacherPage:
    parsed_cursor: int | None = None
    if cursor:
        try:
            parsed_cursor = int(cursor)
        except ValueError as exc:
            raise AppError("VALIDATION_ERROR", "cursor 不合法", status_code=422) from exc
    if status_filter is not None and status_filter not in ("active", "disabled"):
        raise AppError("VALIDATION_ERROR", "status 不合法", status_code=422)
    return list_teachers(
        db,
        cursor=parsed_cursor,
        limit=limit,
        status=status_filter,
        q=q,
    )


@router.post("", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def create_teacher_endpoint(
    payload: TeacherCreateRequest,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> TeacherOut:
    return create_teacher(db, actor=auth.user, payload=payload)


@router.get("/{user_id}", response_model=TeacherOut)
def get_teacher_endpoint(
    user_id: int,
    _: AuthContext = Depends(require_system_admin),
    db: DbSession = Depends(get_db),
) -> TeacherOut:
    return get_teacher(db, user_id)


@router.patch("/{user_id}", response_model=TeacherOut)
def update_teacher_endpoint(
    user_id: int,
    payload: TeacherUpdateRequest,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> TeacherOut:
    return update_teacher(db, actor=auth.user, user_id=user_id, payload=payload)


@router.put("/{user_id}/roles", response_model=TeacherOut)
def replace_roles_endpoint(
    user_id: int,
    payload: RoleAssignmentList,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> TeacherOut:
    return replace_roles(
        db,
        actor=auth.user,
        user_id=user_id,
        assignments=payload.assignments,
    )


@router.post("/{user_id}/password-reset", response_model=PasswordResetResponse)
def reset_password_endpoint(
    user_id: int,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> PasswordResetResponse:
    user, temporary_password = reset_password(db, actor=auth.user, user_id=user_id)
    return PasswordResetResponse(
        user_id=user.id,
        temporary_password=temporary_password,
        must_change_password=True,
    )


@router.post("/{user_id}/revoke-sessions", status_code=status.HTTP_204_NO_CONTENT)
def revoke_user_sessions_endpoint(
    user_id: int,
    auth: AuthContext = Depends(require_system_admin_csrf),
    db: DbSession = Depends(get_db),
) -> None:
    if db.get(User, user_id) is None:
        raise AppError("NOT_FOUND", "教师账号不存在", status_code=404)
    revoke_user_sessions(db, user_id)
    add_audit(
        db,
        actor_type="user",
        actor_id=auth.user.id,
        actor_role_codes=user_role_codes(db, auth.user.id),
        action="user.sessions.revoke",
        target_type="user",
        target_id=user_id,
    )
    db.commit()
