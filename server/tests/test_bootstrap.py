from __future__ import annotations

import pytest
from sqlalchemy import select

from app.cli.bootstrap_admin import BootstrapError, bootstrap_admin
from app.core.security import verify_password
from app.models import AuditLog, Role, SystemSetting, User, UserRole


def test_bootstrap_creates_admin_and_audit(db):
    result = bootstrap_admin(db, "admin", "temporary-password", "系统管理员")

    admin = db.scalar(select(User).where(User.id == result.user_id))
    assert admin is not None
    assert admin.username == "admin"
    assert admin.must_change_password is True
    assert verify_password(admin.password_hash, "temporary-password")
    assert verify_password(admin.password_hash, "wrong-password") is False

    role = db.scalar(
        select(Role)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == admin.id)
    )
    assert role is not None
    assert role.code == "system_admin"
    assert db.get(SystemSetting, "bootstrap_completed") is not None
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "auth.bootstrap_admin"))
    assert audit is not None
    assert audit.result == "success"
    assert "temporary-password" not in str(audit.after_json)


def test_bootstrap_refuses_second_run(db):
    bootstrap_admin(db, "admin", "temporary-password")
    with pytest.raises(BootstrapError, match="禁止重复初始化"):
        bootstrap_admin(db, "admin2", "another-password")
