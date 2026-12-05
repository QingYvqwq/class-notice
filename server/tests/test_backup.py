from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from app.cli.backup import create_backup
from app.cli.restore import load_and_verify, restore_backup


def _prepare_sqlite(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE notices (id INTEGER PRIMARY KEY, title TEXT)")
        connection.execute("INSERT INTO notices (title) VALUES ('备份测试通知')")
        connection.commit()
    finally:
        connection.close()


def test_backup_and_restore_sqlite_with_attachments(tmp_path):
    source_db = tmp_path / "source.db"
    _prepare_sqlite(source_db)
    attachments = tmp_path / "attachments"
    (attachments / "nested").mkdir(parents=True)
    (attachments / "one.png").write_bytes(b"png-one")
    (attachments / "nested" / "two.png").write_bytes(b"png-two")

    backup = create_backup(
        database_url=f"sqlite:///{source_db.as_posix()}",
        attachments_dir=attachments,
        output_dir=tmp_path / "backups",
    )
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["format_version"] == 1
    assert manifest["database"]["kind"] == "sqlite"
    assert manifest["attachments"]["file_count"] == 2
    assert manifest["attachments"]["total_bytes"] == 14
    assert load_and_verify(backup)["database"]["file"] == "database.db"

    target_db = tmp_path / "restored.db"
    target_attachments = tmp_path / "restored-attachments"
    restore_backup(
        backup_dir=backup,
        target_database_url=f"sqlite:///{target_db.as_posix()}",
        attachments_dir=target_attachments,
    )
    connection = sqlite3.connect(target_db)
    try:
        row = connection.execute("SELECT title FROM notices").fetchone()
    finally:
        connection.close()
    assert row == ("备份测试通知",)
    assert (target_attachments / "one.png").read_bytes() == b"png-one"
    assert (target_attachments / "nested" / "two.png").read_bytes() == b"png-two"


def test_restore_rejects_tampered_backup_and_non_empty_target(tmp_path):
    source_db = tmp_path / "source.db"
    _prepare_sqlite(source_db)
    attachments = tmp_path / "attachments"
    attachments.mkdir()
    (attachments / "one.png").write_bytes(b"png-one")
    backup = create_backup(
        database_url=f"sqlite:///{source_db.as_posix()}",
        attachments_dir=attachments,
        output_dir=tmp_path / "backups",
    )

    database_file = backup / "database.db"
    database_file.write_bytes(database_file.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="校验失败"):
        load_and_verify(backup)

    # Recreate a clean backup for the non-empty target check.
    backup = create_backup(
        database_url=f"sqlite:///{source_db.as_posix()}",
        attachments_dir=attachments,
        output_dir=tmp_path / "backups-2",
    )
    target_db = tmp_path / "restored.db"
    _prepare_sqlite(target_db)
    target_attachments = tmp_path / "restored-attachments"
    target_attachments.mkdir()
    (target_attachments / "existing.png").write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        restore_backup(
            backup_dir=backup,
            target_database_url=f"sqlite:///{target_db.as_posix()}",
            attachments_dir=target_attachments,
        )
    restore_backup(
        backup_dir=backup,
        target_database_url=f"sqlite:///{target_db.as_posix()}",
        attachments_dir=target_attachments,
        force=True,
    )
    assert (target_attachments / "one.png").exists()
