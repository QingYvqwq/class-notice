from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.api.schemas import ClassOut, ClassPage, PageMeta
from app.core.audit import add_audit
from app.core.errors import AppError
from app.models import ClassroomClass, DeviceTeacherGrant, PermissionScope, Role, User, UserRole
from app.services.auth import user_role_codes


def _role_and_scopes(db: DbSession, user_id: int):
    return db.execute(
        select(Role.code, PermissionScope)
        .join(UserRole, UserRole.role_id == Role.id)
        .outerjoin(PermissionScope, PermissionScope.user_role_id == UserRole.id)
        .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
    ).all()


def accessible_class_ids(db: DbSession, user: User) -> set[int] | None:
    """Return None for global access, otherwise the allowed class ids."""
    rows = _role_and_scopes(db, user.id)
    role_codes = {row[0] for row in rows}
    if "system_admin" in role_codes:
        return None
    if any(scope is not None and scope.scope_type == "global" for _, scope in rows):
        return None

    ids: set[int] = set()
    for _, scope in rows:
        if scope is None:
            continue
        if scope.scope_type == "school" and scope.school_id is not None:
            ids.update(
                db.scalars(
                    select(ClassroomClass.id).where(ClassroomClass.school_id == scope.school_id)
                ).all()
            )
        elif scope.scope_type == "grade" and scope.grade_id is not None:
            ids.update(
                db.scalars(
                    select(ClassroomClass.id).where(ClassroomClass.grade_id == scope.grade_id)
                ).all()
            )
        elif scope.scope_type == "class" and scope.class_id is not None:
            ids.add(scope.class_id)
    # Current homeroom assignment and active device grants also grant access.
    ids.update(
        db.scalars(
            select(ClassroomClass.id).where(ClassroomClass.homeroom_teacher_id == user.id)
        ).all()
    )
    ids.update(
        db.scalars(
            select(DeviceTeacherGrant.class_id).where(
                DeviceTeacherGrant.teacher_user_id == user.id,
                DeviceTeacherGrant.status == "active",
                DeviceTeacherGrant.revoked_at.is_(None),
            )
        ).all()
    )
    return ids


def can_access_class(db: DbSession, user: User, class_id: int) -> bool:
    allowed = accessible_class_ids(db, user)
    return allowed is None or class_id in allowed


def _class_payload(cls: ClassroomClass) -> ClassOut:
    return ClassOut(
        id=cls.id,
        school_id=cls.school_id,
        grade_id=cls.grade_id,
        homeroom_teacher_id=cls.homeroom_teacher_id,
        name=cls.name,
        status=cls.status,  # type: ignore[arg-type]
    )


def list_classes(
    db: DbSession,
    *,
    user: User,
    cursor: int | None = None,
    limit: int = 20,
    school_id: int | None = None,
    grade_id: int | None = None,
) -> ClassPage:
    statement = select(ClassroomClass).order_by(ClassroomClass.id).limit(limit + 1)
    allowed = accessible_class_ids(db, user)
    if allowed is not None:
        statement = statement.where(ClassroomClass.id.in_(allowed))
    if cursor is not None:
        statement = statement.where(ClassroomClass.id > cursor)
    if school_id is not None:
        statement = statement.where(ClassroomClass.school_id == school_id)
    if grade_id is not None:
        statement = statement.where(ClassroomClass.grade_id == grade_id)
    rows = db.scalars(statement).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return ClassPage(
        items=[_class_payload(row) for row in page_rows],
        page=PageMeta(
            next_cursor=str(page_rows[-1].id) if has_more and page_rows else None,
            has_more=has_more,
        ),
    )


def get_class(db: DbSession, *, user: User, class_id: int) -> ClassOut:
    cls = db.get(ClassroomClass, class_id)
    if cls is None:
        raise AppError("NOT_FOUND", "班级不存在", status_code=404)
    if not can_access_class(db, user, class_id):
        raise AppError("FORBIDDEN", "无权查看该班级", status_code=403)
    return _class_payload(cls)


def assign_homeroom(db: DbSession, *, actor: User, class_id: int, homeroom_teacher_id: int | None) -> ClassOut:
    cls = db.get(ClassroomClass, class_id)
    if cls is None:
        raise AppError("NOT_FOUND", "班级不存在", status_code=404)
    if homeroom_teacher_id is not None:
        teacher = db.get(User, homeroom_teacher_id)
        if teacher is None or teacher.status != "active":
            raise AppError("VALIDATION_ERROR", "班主任账号不存在或不可用", status_code=422)
    old = cls.homeroom_teacher_id
    cls.homeroom_teacher_id = homeroom_teacher_id
    cls.homeroom_assigned_at = datetime.now(timezone.utc) if homeroom_teacher_id is not None else None
    cls.homeroom_assigned_by = actor.id if homeroom_teacher_id is not None else None
    add_audit(
        db,
        actor_type="user",
        actor_id=actor.id,
        actor_role_codes=user_role_codes(db, actor.id),
        action="class.homeroom.assign",
        target_type="class",
        target_id=cls.id,
        scope_type="class",
        scope_id=cls.id,
        before={"homeroom_teacher_id": old},
        after={"homeroom_teacher_id": homeroom_teacher_id},
    )
    db.commit()
    return _class_payload(cls)
