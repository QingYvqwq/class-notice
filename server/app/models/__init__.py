"""Import all models so Alembic sees complete metadata."""

from app.models.attachment import NotificationAttachment
from app.models.audit import AuditLog
from app.models.device import (
    ClassroomDevice,
    DeviceBindingEvent,
    DeviceCredential,
    DevicePairingCode,
    DeviceTeacherGrant,
)
from app.models.notification import (
    Notification,
    NotificationAcknowledgement,
    NotificationEvent,
    NotificationForward,
    NotificationRevision,
)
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
from app.models.sync import SyncChange, SyncCursor
from app.models.system import SystemSetting

__all__ = [
    "AuditLog",
    "ClassroomClass",
    "ClassroomDevice",
    "DeviceBindingEvent",
    "DeviceCredential",
    "DevicePairingCode",
    "DeviceTeacherGrant",
    "Grade",
    "Notification",
    "NotificationAttachment",
    "NotificationAcknowledgement",
    "NotificationEvent",
    "NotificationForward",
    "NotificationRevision",
    "Permission",
    "PermissionScope",
    "Role",
    "RolePermission",
    "School",
    "SyncChange",
    "SyncCursor",
    "Session",
    "SystemSetting",
    "User",
    "UserRole",
]
