from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ClientType = Literal["web_admin", "desktop_teacher"]
UserStatus = Literal["active", "disabled"]
ScopeType = Literal["global", "school", "grade", "class"]


class ScopeIn(BaseModel):
    scope_type: ScopeType
    school_id: int | None = None
    grade_id: int | None = None
    class_id: int | None = None


class ScopeOut(ScopeIn):
    pass


class RoleAssignmentIn(BaseModel):
    role_code: str = Field(min_length=1, max_length=50)
    scopes: list[ScopeIn] = Field(default_factory=list)


class RoleAssignmentOut(BaseModel):
    role_code: str
    scopes: list[ScopeOut]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=512)
    client_type: ClientType = "web_admin"


class SessionInfo(BaseModel):
    id: int
    client_type: ClientType
    created_at: str
    last_seen_at: str | None = None
    expires_at: str | None = None
    current: bool = False


class CurrentUser(BaseModel):
    id: int
    username: str
    display_name: str
    status: UserStatus
    must_change_password: bool
    roles: list[RoleAssignmentOut]


class LoginResponse(BaseModel):
    user: CurrentUser
    session: SessionInfo
    access_token: str | None = None
    csrf_token: str | None = None


class SessionList(BaseModel):
    items: list[SessionInfo]


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=1, max_length=512)


class TeacherCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    initial_password: str | None = Field(default=None, min_length=1, max_length=512)
    role_assignments: list[RoleAssignmentIn] = Field(default_factory=list)


class TeacherUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    status: UserStatus | None = None


class RoleAssignmentList(BaseModel):
    assignments: list[RoleAssignmentIn] = Field(default_factory=list)


class TeacherOut(BaseModel):
    id: int
    username: str
    display_name: str
    status: UserStatus
    must_change_password: bool
    roles: list[RoleAssignmentOut]
    temporary_password: str | None = None
    last_login_at: str | None = None
    created_at: str
    updated_at: str


class PageMeta(BaseModel):
    next_cursor: str | None = None
    has_more: bool = False


class TeacherPage(BaseModel):
    items: list[TeacherOut]
    page: PageMeta


class PasswordResetResponse(BaseModel):
    user_id: int
    temporary_password: str
    must_change_password: bool


class ClassOut(BaseModel):
    id: int
    school_id: int
    grade_id: int
    homeroom_teacher_id: int | None = None
    name: str
    status: UserStatus


class ClassPage(BaseModel):
    items: list[ClassOut]
    page: PageMeta


class GradeOut(BaseModel):
    id: int
    school_id: int
    name: str
    status: UserStatus


class SchoolOut(BaseModel):
    id: int
    code: str
    name: str
    status: UserStatus
    grades: list[GradeOut] = Field(default_factory=list)


class OrganizationOut(BaseModel):
    schools: list[SchoolOut] = Field(default_factory=list)


class ClassCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    school_id: int
    grade_id: int
    homeroom_teacher_id: int | None = None


class ClassUpdateRequest(BaseModel):
    homeroom_teacher_id: int | None = None


class DeviceEnrollmentRequest(BaseModel):
    installation_id: str = Field(min_length=8, max_length=100)
    app_version: str | None = Field(default=None, max_length=50)
    hardware_info: dict | None = None


class DeviceEnrollmentSession(BaseModel):
    enrollment_id: str
    qr_payload: str
    expires_at: str
    status: Literal["pending", "bound", "expired", "revoked"]
    enrollment_secret: str


class DeviceOut(BaseModel):
    id: int
    public_id: str
    class_id: int | None = None
    status: Literal["unbound", "active", "revoked"]
    is_online: bool = False
    label: str | None = None
    app_version: str | None = None
    last_seen_at: str | None = None
    created_at: str


class DeviceEnrollmentStatus(BaseModel):
    enrollment_id: str
    status: Literal["pending", "bound", "expired", "revoked"]
    device: DeviceOut | None = None


class DeviceBindRequest(BaseModel):
    pairing_code: str = Field(min_length=8, max_length=200)
    class_id: int


class DevicePage(BaseModel):
    items: list[DeviceOut]
    page: PageMeta


class DeviceTeacherGrantRequest(BaseModel):
    pairing_code: str = Field(min_length=8, max_length=200)


class TeacherGrantCode(BaseModel):
    enrollment_id: str
    qr_payload: str
    expires_at: str
    status: Literal["pending", "bound", "expired", "revoked"]


class DeviceTeacherGrant(BaseModel):
    id: int
    device_id: int
    class_id: int
    teacher_user_id: int
    status: Literal["active", "revoked"]
    capabilities: list[str]
    granted_at: str | None = None


NotificationCategory = Literal["homework", "teaching", "exam", "temporary", "school", "other"]
NotificationPriority = Literal["normal", "important", "urgent"]
NotificationStatus = Literal["draft", "published", "delivered", "confirmed", "revoked", "undeliverable"]


class NotificationCreateRequest(BaseModel):
    class_id: int
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)
    category: NotificationCategory
    priority: NotificationPriority
    valid_from: str | None = None
    valid_until: str | None = None


class NotificationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, min_length=1)
    category: NotificationCategory | None = None
    priority: NotificationPriority | None = None
    valid_from: str | None = None
    valid_until: str | None = None
    change_summary: str | None = Field(default=None, max_length=500)


class PublishRequest(BaseModel):
    publish_at: str | None = None


class RevokeRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class NotificationOut(BaseModel):
    id: int
    class_id: int
    school_id: int
    grade_id: int
    title: str
    body: str
    category: NotificationCategory
    priority: NotificationPriority
    status: NotificationStatus
    version: int
    display_duration_seconds: int
    published_at: str | None = None
    scheduled_for: str | None = None
    revoked_at: str | None = None
    valid_from: str
    valid_until: str
    created_by: int
    created_at: str
    updated_at: str
    lock_version: int
    attachments: list["AttachmentOut"] = Field(default_factory=list)


class NotificationRevisionOut(BaseModel):
    id: int
    notification_id: int
    version: int
    title: str
    body: str
    category: NotificationCategory
    priority: NotificationPriority
    created_by: int
    created_at: str
    change_summary: str | None = None


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    page: PageMeta


class NotificationRevisionPage(BaseModel):
    items: list[NotificationRevisionOut]
    page: PageMeta


class EventReportRequest(BaseModel):
    event_type: Literal["delivered", "displayed"]
    notification_version: int = Field(ge=1)
    occurred_at: str


class NotificationEventOut(BaseModel):
    id: int
    notification_id: int
    notification_version: int
    event_type: str
    occurred_at: str
    received_at: str
    idempotency_key: str


class AcknowledgementOut(BaseModel):
    notification_id: int
    notification_version: int
    teacher_id: int
    confirmed_at: str


class NotificationVersionStatus(BaseModel):
    version: int
    revision_created_at: str
    delivered_count: int = 0
    displayed_count: int = 0
    first_delivered_at: str | None = None
    last_delivered_at: str | None = None
    first_displayed_at: str | None = None
    last_displayed_at: str | None = None
    acknowledged_by: int | None = None
    acknowledged_by_name: str | None = None
    acknowledged_at: str | None = None
    forwarded_count: int = 0
    first_forwarded_at: str | None = None
    last_forwarded_at: str | None = None
    forwarded_by: int | None = None
    forwarded_by_name: str | None = None


class NotificationStatusEventOut(BaseModel):
    kind: Literal["delivered", "displayed", "acknowledged", "forwarded"]
    notification_version: int
    occurred_at: str
    actor_id: int | None = None
    actor_name: str | None = None
    device_id: int | None = None
    device_name: str | None = None


class NotificationStatusOut(BaseModel):
    notification_id: int
    current_version: int
    versions: list[NotificationVersionStatus]
    timeline: list[NotificationStatusEventOut]


class ForwardRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class ForwardOut(BaseModel):
    notification_id: int
    notification_version: int
    teacher_id: int
    forwarded_at: str


class AttachmentOut(BaseModel):
    id: int
    notification_id: int
    notification_version: int
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    width: int | None = None
    height: int | None = None
    status: Literal["ready", "rejected", "missing"]
    created_at: str


class WsTicketOut(BaseModel):
    ticket: str
    expires_at: str
    ws_url: str


class SyncChangeOut(BaseModel):
    cursor: int
    entity_type: str
    entity_id: int
    notification_version: int | None = None
    operation: str
    occurred_at: str


class SyncChangesResponse(BaseModel):
    changes: list[SyncChangeOut]
    next_cursor: int
    has_more: bool


class SyncAckRequest(BaseModel):
    cursor: int = Field(ge=0)


class SyncStateOut(BaseModel):
    class_id: int
    cursor: int
    last_sync_at: str | None = None
    server_time: str
    device_online: bool
    heartbeat_interval_seconds: int
    offline_after_seconds: int
    missed_heartbeats_threshold: int


class AuditLogOut(BaseModel):
    id: int
    actor_type: str
    actor_id: int | None = None
    action: str
    target_type: str
    target_id: int | None = None
    result: str
    created_at: str


class AuditLogPage(BaseModel):
    items: list[AuditLogOut]
    page: PageMeta
