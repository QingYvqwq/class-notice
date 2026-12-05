"""Create a portable database + attachment backup without storing secrets.

Usage:
    python -m app.cli.backup --output var/backups

MySQL backups require the ``mysqldump`` client on PATH (or MYSQLDUMP_BIN).
SQLite backups use the Python sqlite3 backup API.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import get_settings

FORMAT_VERSION = 1


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _mysql_client_env(password: str | None) -> dict[str, str]:
    environment = os.environ.copy()
    if password:
        environment["MYSQL_PWD"] = password
    else:
        environment.pop("MYSQL_PWD", None)
    return environment


def _mysql_args(url, executable: str) -> list[str]:
    args = [executable]
    if url.host:
        args.extend(["--host", url.host])
    if url.port:
        args.extend(["--port", str(url.port)])
    if url.username:
        args.extend(["--user", url.username])
    args.append("--default-character-set=utf8mb4")
    return args


def _backup_sqlite(database: str, destination: Path) -> None:
    source_path = Path(database).resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"SQLite 数据库不存在: {source_path}")
    source = sqlite3.connect(source_path)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def _backup_mysql(url, destination: Path) -> None:
    executable = os.environ.get("MYSQLDUMP_BIN", "mysqldump")
    args = _mysql_args(url, executable)
    args.extend(
        [
            "--single-transaction",
            "--routines",
            "--triggers",
            "--events",
            "--no-tablespaces",
            url.database or "",
        ]
    )
    with destination.open("wb") as handle:
        subprocess.run(
            args,
            stdout=handle,
            stderr=subprocess.PIPE,
            check=True,
            env=_mysql_client_env(url.password),
        )


def _archive_attachments(source: Path, destination: Path) -> tuple[int, int]:
    file_count = 0
    total_bytes = 0
    with tarfile.open(destination, "w:gz") as archive:
        if source.exists():
            for path in sorted(source.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                file_count += 1
                total_bytes += path.stat().st_size
                archive.add(path, arcname=path.relative_to(source))
    return file_count, total_bytes


def create_backup(
    *,
    database_url: str,
    attachments_dir: Path,
    output_dir: Path,
) -> Path:
    url = make_url(database_url)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = output_dir / f"class-notice-{timestamp}"
    suffix = 1
    while backup_dir.exists():
        suffix += 1
        backup_dir = output_dir / f"class-notice-{timestamp}-{suffix}"
    backup_dir.mkdir(parents=True)

    with tempfile.TemporaryDirectory() as temporary:
        staging = Path(temporary)
        if url.get_backend_name() == "sqlite":
            database_file = staging / "database.db"
            _backup_sqlite(url.database or "", database_file)
            database_kind = "sqlite"
        elif url.get_backend_name() == "mysql":
            database_file = staging / "database.sql"
            _backup_mysql(url, database_file)
            database_kind = "mysql"
        else:
            raise ValueError(f"不支持的数据库类型: {url.get_backend_name()}")

        shutil.move(str(database_file), backup_dir / database_file.name)
        attachment_file = backup_dir / "attachments.tar.gz"
        file_count, total_bytes = _archive_attachments(attachments_dir, attachment_file)

        database_path = backup_dir / database_file.name
        manifest = {
            "format_version": FORMAT_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "database": {
                "kind": database_kind,
                "file": database_file.name,
                "sha256": _sha256(database_path),
                "sanitized_url": url.render_as_string(hide_password=True),
            },
            "attachments": {
                "file": attachment_file.name,
                "sha256": _sha256(attachment_file),
                "file_count": file_count,
                "total_bytes": total_bytes,
            },
        }
        (backup_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return backup_dir


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="备份班级通知数据库和附件")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("var/backups"),
        help="备份根目录（默认 var/backups，不能提交到 Git）",
    )
    args = parser.parse_args()
    backup = create_backup(
        database_url=settings.database_url,
        attachments_dir=Path(settings.attachment_storage_dir),
        output_dir=args.output,
    )
    print(str(backup))


if __name__ == "__main__":
    main()
