from __future__ import annotations

import argparse
import getpass
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    AuditLog,
    ClassroomClass,
    Grade,
    PermissionScope,
    Role,
    School,
    SystemSetting,
    User,
    UserRole,
)

ROLE_SEEDS = {
    "system_admin": "系统管理员",
    "school_admin": "学校管理员",
    "grade_admin": "年级管理员",
    "homeroom_teacher": "班主任",
    "subject_teacher": "任课教师",
}
BOOTSTRAP_MARKER = "bootstrap_completed"


class BootstrapError(Exception):
    pass


@dataclass(frozen=True)
class BootstrapResult:
    user_id: int
    username: str


def _ensure_roles(session: Session) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for code, name in ROLE_SEEDS.items():
        role = session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=name, is_system=True)
            session.add(role)
            session.flush()
        roles[code] = role
    return roles


def _ensure_pilot_organization(session: Session) -> tuple[School, Grade, ClassroomClass]:
    school = session.scalar(select(School).where(School.code == "PILOT"))
    if school is None:
        school = School(code="PILOT", name="试点学校")
        session.add(school)
        session.flush()

    grade = session.scalar(
        select(Grade).where(Grade.school_id == school.id, Grade.name == "试点年级")
    )
    if grade is None:
        grade = Grade(school_id=school.id, name="试点年级")
        session.add(grade)
        session.flush()

    classroom = session.scalar(
        select(ClassroomClass).where(
            ClassroomClass.grade_id == grade.id,
            ClassroomClass.name == "试点班级",
        )
    )
    if classroom is None:
        classroom = ClassroomClass(
            school_id=school.id,
            grade_id=grade.id,
            name="试点班级",
        )
        session.add(classroom)
        session.flush()
    return school, grade, classroom


def bootstrap_admin(
    session: Session,
    username: str,
    password: str,
    display_name: str = "系统管理员",
) -> BootstrapResult:
    """Create the first system administrator.

    Refuses to run twice or when a system administrator already exists.
    The caller is responsible for committing; this function commits atomically.
    """
    if not username.strip():
        raise BootstrapError("管理员用户名不能为空")
    if not password:
        raise BootstrapError("管理员密码不能为空")
    if session.get(SystemSetting, BOOTSTRAP_MARKER) is not None:
        raise BootstrapError("系统已完成初始化，禁止重复初始化")

    existing_admin = session.scalar(
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "system_admin", UserRole.revoked_at.is_(None))
    )
    if existing_admin is not None:
        raise BootstrapError("已存在系统管理员，禁止重复初始化")

    roles = _ensure_roles(session)
    school, _, _ = _ensure_pilot_organization(session)

    username = username.strip()
    admin = User(
        username=username,
        password_hash=hash_password(password),
        display_name=display_name.strip() or "系统管理员",
        status="active",
        must_change_password=True,
    )
    session.add(admin)
    session.flush()

    user_role = UserRole(user_id=admin.id, role_id=roles["system_admin"].id)
    session.add(user_role)
    session.flush()
    session.add(
        PermissionScope(
            user_role_id=user_role.id,
            scope_type="global",
            created_by=admin.id,
        )
    )
    session.add(
        AuditLog(
            actor_type="system",
            action="auth.bootstrap_admin",
            target_type="user",
            target_id=admin.id,
            scope_type="global",
            result="success",
            after_json={
                "username": admin.username,
                "school_id": school.id,
                "role": "system_admin",
            },
        )
    )
    session.add(
        SystemSetting(
            key=BOOTSTRAP_MARKER,
            value={
                "user_id": admin.id,
                "username": admin.username,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    )
    session.commit()
    return BootstrapResult(user_id=admin.id, username=admin.username)


def _read_password() -> str:
    env_password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD")
    if env_password:
        return env_password
    first = getpass.getpass("初始管理员密码: ")
    second = getpass.getpass("再次输入密码: ")
    if first != second:
        raise BootstrapError("两次输入的密码不一致")
    return first


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize the first system administrator")
    parser.add_argument("--username", default=os.environ.get("BOOTSTRAP_ADMIN_USERNAME", "admin"))
    parser.add_argument(
        "--display-name",
        default=os.environ.get("BOOTSTRAP_ADMIN_DISPLAY_NAME", "系统管理员"),
    )
    args = parser.parse_args(argv)

    try:
        password = _read_password()
        with SessionLocal() as session:
            result = bootstrap_admin(
                session,
                username=args.username,
                password=password,
                display_name=args.display_name,
            )
    except BootstrapError as exc:
        print(f"bootstrap failed: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"bootstrap failed: {type(exc).__name__}", file=sys.stderr)
        return 1

    print(f"bootstrap completed for user: {result.username}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
