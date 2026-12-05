from __future__ import annotations

import os
import sys
from pathlib import Path

E2E_ROOT = Path(__file__).resolve().parent
REPO_ROOT = E2E_ROOT.parent
SERVER_ROOT = REPO_ROOT / "server"
RUNTIME = E2E_ROOT / ".runtime"

db_path = Path(os.environ.get("E2E_DB_PATH", RUNTIME / "e2e.db"))
attachments = Path(os.environ.get("E2E_ATTACHMENTS_DIR", RUNTIME / "attachments"))
admin_password = os.environ.get("E2E_ADMIN_PASSWORD", "AdminE2E!23")

db_path.parent.mkdir(parents=True, exist_ok=True)
attachments.mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
os.environ["APP_ENV"] = "development"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["PAIRING_CODE_TTL_SECONDS"] = "600"
os.environ["WEB_ADMIN_SESSION_TTL_MINUTES"] = "60"
os.environ["MAX_NOTIFICATION_VALIDITY_HOURS"] = "168"
os.environ["ATTACHMENT_STORAGE_DIR"] = str(attachments)

sys.path.insert(0, str(SERVER_ROOT))

from app import models  # noqa: F401,E402
from app.cli.bootstrap_admin import bootstrap_admin  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import ClassroomClass  # noqa: E402

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

with SessionLocal() as session:
    result = bootstrap_admin(session, "admin", admin_password, "系统管理员")
    classroom = session.query(ClassroomClass).order_by(ClassroomClass.id).first()
    classroom.homeroom_teacher_id = result.user_id
    session.commit()
    print(f"seeded class_id={classroom.id} admin_id={result.user_id}")
