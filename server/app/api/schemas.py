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
