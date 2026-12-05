from __future__ import annotations

from app.db.session import SessionLocal
from app.services.notifications import publish_due_notifications


def main() -> int:
    with SessionLocal() as session:
        count = publish_due_notifications(session)
    print(f"published {count} scheduled notification(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
