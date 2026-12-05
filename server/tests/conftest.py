from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

SERVER_ROOT = Path(__file__).resolve().parents[1]
TEST_DB = SERVER_ROOT / "test_class_notice.db"

os.environ["APP_ENV"] = "test"
# Opt-in MySQL test run:
# CLASS_NOTICE_TEST_MYSQL_URL=mysql+pymysql://... pytest
os.environ["DATABASE_URL"] = os.environ.get(
    "CLASS_NOTICE_TEST_MYSQL_URL",
    f"sqlite:///{TEST_DB.as_posix()}",
)
os.environ["LOG_LEVEL"] = "WARNING"
# Test-only policy value. The real WebUI admin TTL is still PENDING (P03).
os.environ["WEB_ADMIN_SESSION_TTL_MINUTES"] = "60"
# Test-only QR TTL. The real QR TTL is still PENDING (P02).
os.environ["PAIRING_CODE_TTL_SECONDS"] = "600"
# Test-only maximum validity; final value is PENDING (P01).
os.environ["MAX_NOTIFICATION_VALIDITY_HOURS"] = "168"
os.environ["ATTACHMENT_STORAGE_DIR"] = tempfile.mkdtemp(prefix="class-notice-attachments-")

from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: F401,E402
from app.core.rate_limit import get_enrollment_limiter, get_login_limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    get_login_limiter(5, 300).clear()
    get_enrollment_limiter(10, 60).clear()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
