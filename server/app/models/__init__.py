"""Import all models so Alembic sees complete metadata."""

from app.models.audit import AuditLog
from app.models.identity import (
    Permission,
    PermissionScope,
    Role,
    RolePermission,
    Session,
    User,
    UserRole,
)
from app.models.organization import ClassroomClass, Grade, School
from app.models.system import SystemSetting

__all__ = [
    "AuditLog",
    "ClassroomClass",
    "Grade",
    "Permission",
    "PermissionScope",
    "Role",
    "RolePermission",
    "School",
    "Session",
    "SystemSetting",
    "User",
    "UserRole",
]
