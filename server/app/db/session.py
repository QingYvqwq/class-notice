from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _engine_kwargs(database_url: str) -> dict:
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    if database_url.startswith("mysql") and os.environ.get("APP_ENV") == "test":
        # The pytest fixtures keep a long-lived session while API requests commit
        # through other sessions. MySQL's default REPEATABLE READ would keep the
        # fixture's snapshot stale; production request sessions do not behave this
        # way, so READ COMMITTED is limited to the test environment.
        kwargs["isolation_level"] = "READ COMMITTED"
    return kwargs


settings = get_settings()
engine = create_engine(settings.database_url, **_engine_kwargs(settings.database_url))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
