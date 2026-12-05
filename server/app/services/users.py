from __future__ import annotations

import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import (
    RoleAssignmentIn,
    ScopeIn,
    TeacherCreateRequest,
    TeacherOut,
    TeacherPage,
    PageMeta,
    TeacherUpdateRequest,
)
from app.core.audit import add_audit
from app.core.errors import AppError
from app.core.security import hash_password
from app.models import (
    ClassroomClass,
    Grade,
    PermissionScope,
    Role,
    School,
    User,
    UserRole,
)
from app.services.auth import revoke_user_sessions, user_roles, user_role_codes

ALLOWED_ADMIN_ROLE_CODES = {
    "school_admin",
    "grade_admin",
    "homeroom_teacher",
    "subject_teacher",
}


def _validate_scope(db: DbSession, scope: ScopeIn) -> None:
    if scope.scope_type == "global":
        if any(value is not None for value in (scope.school_id, scope.grade_id, scope.class_id)):
            raise AppError("VALIDATION_ERROR", "global 范围不能带学校/年级/班级 ID", 422)
        return
    if scope.scope_type == "school":
        if scope.school_id is None or scope.grade_id is not None or scope.class_id is not None:
            raise AppError("VALIDATION_ERROR", "school 范围需要且仅需要 school_id", 422)
        if db.get(School, scope.school_id) is None:
            raise AppError("VALIDATION_ERROR", "学校不存在", 422)
        return
    if scope.scope_type == "grade":
        if scope.school_id is None or scope.grade_id is None or scope.class_id is not None:
            raise AppError("VALIDATION_ERROR", "grade 范围需要 school_id 和 grade_id", 422)
        grade = db.get(Grade, scope.grade_id)
        if grade is None or grade.school_id != scope.school_id:
            raise AppError("VALIDATION_ERROR", "年级不存在或不属于该学校", 422)
        return
    if scope.scope_type == "class":
        if scope.class_id is None or scope.school_id is not None or scope.grade_id is not None:
            raise AppError("VALIDATION_ERROR", "class 范围需要且仅需要 class_id", 422)
        if db.get(ClassroomClass, scope.class_id) is None:
            raise AppError("VALIDATION_ERROR", "班级不存在", 422)
        return
    raise AppError("VALIDATION_ERROR", "未知范围类型", 422)


def _validate_assignments(
    db: DbSession, assignments: list[RoleAssignmentIn]
) -> list[tuple[Role, list[ScopeIn]]]:
    seen: set[str] = set()
    result: list[tuple[Role, list[ScopeIn]]] = []
    for assignment in assignments:
        code = assignment.role_code.strip()
        if code in seen:
            raise AppError("VALIDATION_ERROR", f"角色重复: {code}", 422)
        seen.add(code)
        if code not in ALLOWED_ADMIN_ROLE_CODES:
            raise AppError(
                "VALIDATION_ERROR",
                f"不能通过管理 API 分配角色: {code}",
                422,
            )
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            raise AppError("VALIDATION_ERROR", f"角色不存在: {code}", 422)
        for scope in assignment.scopes:
            _validate_scope(db, scope)
        result.append((role, assignment.scopes))
    return result


def _grant(db: DbSession, user: User, role: Role, scopes: list[ScopeIn], actor_id: int) -> None:
    user_role = UserRole(user_id=user.id, role_id=role.id, assigned_by=actor_id)
    db.add(user_role)
    db.flush()
    for scope in scopes:
        db.add(
            PermissionScope(
                user_role_id=user_role.id,
                scope_type=scope.scope_type,
                school_id=scope.school_id,
                grade_id=scope.grade_id,
                class_id=scope.class_id,
                created_by=actor_id,
            )
        )


def _teacher_payload(db: DbSession, user: User, temporary_password: str | None = None) -> TeacherOut:
    return TeacherOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        status=user.status,  # type: ignore[arg-type]
        must_change_password=user.must_change_password,
        roles=user_roles(db, user.id),
        temporary_password=temporary_password,
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
        created_at=user.created_at.isoformat(),
        updated_at=user.updated_at.isoformat(),
    )


def create_teacher(
    db: DbSession,
    *,
    actor: User,
    payload: TeacherCreateRequest,
) -> TeacherOut:
    username = payload.username.strip()
    if db.scalar(select(User).where(User.username == username)) is not None:
        raise AppError("CONFLICT", "用户名已存在", status_code=409)
    assignments = _validate_assignments(db, payload.role_assignments)
    generated_password: str | None = None
    if payload.initial_password:
        password = payload.initial_password
    else:
        password = secrets.token_urlsafe(12)
        generated_password = password

    user = User(
        username=username,
        password_hash=hash_password(password),
        display_name=payload.display_name.strip(),
        status="active",
        must_change_password=True,
        created_by=actor.id,
    )
    db.add(user)
    db.flush()
    for role, scopes in assignments:
        _grant(db, user, role, scopes, actor.id)
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="user.create",
        target_type="user",
        target_id=user.id,
        after={
            "username": user.username,
            "roles": [role.code for role, _ in assignments],
            "password_generated": generated_password is not None,
        },
    )
    db.commit()
    return _teacher_payload(db, user, generated_password)


def list_teachers(
    db: DbSession,
    *,
    cursor: int | None = None,
    limit: int = 20,
    status: str | None = None,
    q: str | None = None,
) -> TeacherPage:
    statement = select(User).order_by(User.id).limit(limit + 1)
    if cursor is not None:
        statement = statement.where(User.id > cursor)
    if status:
        statement = statement.where(User.status == status)
    if q:
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            (User.username.like(pattern)) | (User.display_name.like(pattern))
        )
    users = db.scalars(statement).all()
    has_more = len(users) > limit
    page_users = users[:limit]
    return TeacherPage(
        items=[_teacher_payload(db, user) for user in page_users],
        page=PageMeta(
            next_cursor=str(page_users[-1].id) if has_more and page_users else None,
            has_more=has_more,
        ),
    )


def get_teacher(db: DbSession, user_id: int) -> TeacherOut:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "教师账号不存在", status_code=404)
    return _teacher_payload(db, user)


def update_teacher(
    db: DbSession,
    *,
    actor: User,
    user_id: int,
    payload: TeacherUpdateRequest,
) -> TeacherOut:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "教师账号不存在", status_code=404)
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.status is not None:
        user.status = payload.status
        if payload.status == "disabled":
            user.disabled_at = datetime.now(timezone.utc)
            revoke_user_sessions(db, user.id)
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="user.update",
        target_type="user",
        target_id=user.id,
        after={"display_name": user.display_name, "status": user.status},
    )
    db.commit()
    return _teacher_payload(db, user)


def replace_roles(
    db: DbSession,
    *,
    actor: User,
    user_id: int,
    assignments: list[RoleAssignmentIn],
) -> TeacherOut:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "教师账号不存在", status_code=404)
    validated = _validate_assignments(db, assignments)
    old_user_roles = db.scalars(select(UserRole).where(UserRole.user_id == user.id)).all()
    old_ids = [item.id for item in old_user_roles]
    if old_ids:
        db.execute(
            PermissionScope.__table__.delete().where(PermissionScope.user_role_id.in_(old_ids))
        )
        db.execute(UserRole.__table__.delete().where(UserRole.user_id == user.id))
    for role, scopes in validated:
        _grant(db, user, role, scopes, actor.id)
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="user.roles.replace",
        target_type="user",
        target_id=user.id,
        after={"roles": [role.code for role, _ in validated]},
    )
    db.commit()
    return _teacher_payload(db, user)


def reset_password(
    db: DbSession,
    *,
    actor: User,
    user_id: int,
) -> tuple[User, str]:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "教师账号不存在", status_code=404)
    temporary_password = secrets.token_urlsafe(12)
    user.password_hash = hash_password(temporary_password)
    user.must_change_password = True
    user.password_changed_at = datetime.now(timezone.utc)
    revoke_user_sessions(db, user.id)
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="user.password.reset",
        target_type="user",
        target_id=user.id,
        after={"password_generated": True},
    )
    db.commit()
    return user, temporary_password
