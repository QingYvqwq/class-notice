"""Restore a backup created by ``app.cli.backup``.

The restore target must be explicit. MySQL restores require the target database
to already exist; the script does not create databases or drop existing data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import tarfile
from pathlib import Path

from sqlalchemy.engine import make_url

FORMAT_VERSION = 1


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_and_verify(backup_dir: Path) -> dict:
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"备份清单不存在: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format_version") != FORMAT_VERSION:
        raise ValueError("不支持的备份格式版本")
    for key in ("database", "attachments"):
        item = manifest.get(key)
        if not isinstance(item, dict) or not item.get("file") or not item.get("sha256"):
            raise ValueError(f"备份清单缺少 {key} 信息")
        path = backup_dir / item["file"]
        if not path.exists():
            raise FileNotFoundError(f"备份文件不存在: {path}")
        if _sha256(path) != item["sha256"]:
            raise ValueError(f"备份文件校验失败: {path.name}")
    return manifest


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


def _restore_mysql(database_file: Path, target_url) -> None:
    executable = os.environ.get("MYSQL_BIN", "mysql")
    args = _mysql_args(target_url, executable)
    if target_url.database:
        args.append(target_url.database)
    environment = os.environ.copy()
    if target_url.password:
        environment["MYSQL_PWD"] = target_url.password
    else:
        environment.pop("MYSQL_PWD", None)
    with database_file.open("rb") as handle:
        subprocess.run(args, stdin=handle, check=True, env=environment)


def _restore_sqlite(database_file: Path, target_database: str, force: bool) -> None:
    target = Path(target_database).resolve()
    if target.exists() and not force:
        raise FileExistsError(f"目标 SQLite 数据库已存在，追加 --force: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    source = sqlite3.connect(database_file)
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()


def _restore_attachments(archive_path: Path, attachments_dir: Path, force: bool) -> None:
    if attachments_dir.exists() and any(attachments_dir.iterdir()) and not force:
        raise FileExistsError(f"附件目录非空，追加 --force: {attachments_dir}")
    attachments_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extractall(attachments_dir, filter="data")


def restore_backup(
    *,
    backup_dir: Path,
    target_database_url: str,
    attachments_dir: Path,
    force: bool = False,
) -> dict:
    manifest = load_and_verify(backup_dir)
    target_url = make_url(target_database_url)
    backup_kind = manifest["database"]["kind"]
    target_kind = target_url.get_backend_name()
    if backup_kind != target_kind:
        raise ValueError(f"备份数据库类型 {backup_kind} 与目标 {target_kind} 不一致")

    database_file = backup_dir / manifest["database"]["file"]
    if target_kind == "sqlite":
        _restore_sqlite(database_file, target_url.database or "", force)
    elif target_kind == "mysql":
        _restore_mysql(database_file, target_url)
    else:
        raise ValueError(f"不支持的目标数据库类型: {target_kind}")

    _restore_attachments(
        backup_dir / manifest["attachments"]["file"],
        attachments_dir,
        force,
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="恢复班级通知数据库和附件备份")
    parser.add_argument("--backup", type=Path, required=True, help="备份目录")
    parser.add_argument(
        "--target-database-url",
        required=True,
        help="恢复目标数据库 URL；MySQL 目标库必须已存在",
    )
    parser.add_argument(
        "--attachments-dir",
        type=Path,
        required=True,
        help="恢复目标附件目录",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="覆盖已有 SQLite 数据库或非空附件目录",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="确认这是恢复操作，不是备份",
    )
    args = parser.parse_args()
    if not args.yes:
        parser.error("恢复会覆盖目标数据，请追加 --yes 明确确认")
    manifest = restore_backup(
        backup_dir=args.backup,
        target_database_url=args.target_database_url,
        attachments_dir=args.attachments_dir,
        force=args.force,
    )
    print(
        json.dumps(
            {
                "restored_from": str(args.backup),
                "created_at": manifest.get("created_at"),
                "database_kind": manifest["database"]["kind"],
                "attachments": manifest["attachments"].get("file_count", 0),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
