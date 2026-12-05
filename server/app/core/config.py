from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings.

    Values whose business rule is still PENDING are optional and have no
    hard-coded default.  A missing value must not silently become a decision.
    """

    app_name: str = "Class Notice API"
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = "INFO"
    database_url: str = Field(min_length=1)
    cors_origins: str = ""

    bootstrap_admin_username: str = "admin"
    bootstrap_admin_display_name: str = "系统管理员"

    # Login rate limiting. Exact security policy is still PENDING (P06);
    # these are implementation defaults and are configurable.
    login_rate_limit_attempts: int = Field(default=5, ge=1)
    login_rate_limit_window_seconds: int = Field(default=300, ge=1)
    enrollment_rate_limit_attempts: int = Field(default=10, ge=1)
    enrollment_rate_limit_window_seconds: int = Field(default=60, ge=1)
    ws_ticket_ttl_seconds: int = Field(default=30, ge=1)
    ws_public_url: str = "ws://127.0.0.1:8000/ws/v1"
    scheduler_interval_seconds: int = Field(default=15, ge=5)
    session_cookie_name: str = "cn_session"
    csrf_cookie_name: str = "cn_csrf"

    attachment_storage_dir: str = "var/attachments"
    attachment_max_files: int = Field(default=9, ge=1)
    attachment_max_file_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    attachment_max_total_bytes: int = Field(default=100 * 1024 * 1024, ge=1)
    attachment_allowed_formats: str = "JPEG,PNG,WEBP"

    # Confirmed heartbeat/offline policy.
    heartbeat_interval_seconds: int = Field(default=20, ge=1)
    offline_after_seconds: int = Field(default=60, ge=1)
    missed_heartbeats_threshold: int = Field(default=3, ge=1)

    # PENDING parameters.  None means "not decided / not configured".
    web_admin_session_ttl_minutes: int | None = Field(default=None, ge=1)
    web_admin_idle_timeout_minutes: int | None = Field(default=None, ge=1)
    windows_session_ttl_minutes: int | None = Field(default=None, ge=1)
    device_credential_ttl_minutes: int | None = Field(default=None, ge=1)
    pairing_code_ttl_seconds: int | None = Field(default=None, ge=1)
    max_notification_validity_hours: int | None = Field(default=None, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
