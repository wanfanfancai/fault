#!/usr/bin/env python3
"""Database backup and restore tool for PostgreSQL."""

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from utils.config import settings
from utils.logger import logger


def _connection():
    raw = settings.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    parsed = urlparse(raw)
    if parsed.scheme not in {"postgresql", "postgres"}:
        raise RuntimeError(f"DATABASE_URL 不是 PostgreSQL: {settings.database_url}")
    return {
        "host": parsed.hostname or "localhost",
        "port": str(parsed.port or 5432),
        "user": parsed.username or "fault",
        "password": parsed.password or "",
        "dbname": parsed.path.lstrip("/") or "industrial_fault",
    }


def _run_pg(command, backup_path):
    target = _connection()
    env = os.environ.copy()
    env["PGPASSWORD"] = target["password"]
    args = [
        command,
        "-h", target["host"],
        "-p", target["port"],
        "-U", target["user"],
        "-d", target["dbname"],
        "-Fc",
        "-f", backup_path,
    ]
    if command == "pg_restore":
        args = [
            command,
            "-h", target["host"],
            "-p", target["port"],
            "-U", target["user"],
            "-d", target["dbname"],
            "--clean",
            "--if-exists",
            backup_path,
        ]
    return subprocess.run(args, env=env, capture_output=True, text=True)


def backup_database():
    logger.info("=" * 60)
    logger.info("Database Backup")
    logger.info("=" * 60)

    backup_dir = "backups"
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"industrial_fault_{timestamp}.dump")

    try:
        result = _run_pg("pg_dump", backup_path)
        if result.returncode != 0:
            logger.error(result.stderr.strip() or "pg_dump 执行失败")
            logger.info("需要本机可执行 pg_dump，或在 PostgreSQL 容器内导出")
            return False

        size_mb = os.path.getsize(backup_path) / (1024 * 1024)
        logger.info(f"[OK] Backup successful")
        logger.info(f"File: {backup_path}")
        logger.info(f"Size: {size_mb:.2f} MB")

        backups = sorted(Path(backup_dir).glob("*.dump"))
        if len(backups) > 10:
            for old_backup in backups[:-10]:
                os.remove(old_backup)
                logger.info(f"  Deleted: {old_backup.name}")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Backup error: {str(e)}")
        return False


def restore_database(backup_file: str):
    logger.info("=" * 60)
    logger.info("Database Restore")
    logger.info("=" * 60)

    if not os.path.exists(backup_file):
        logger.error(f"Backup file not found: {backup_file}")
        return False

    try:
        result = _run_pg("pg_restore", backup_file)
        if result.returncode != 0:
            logger.error(result.stderr.strip() or "pg_restore 执行失败")
            return False
        logger.info("[OK] Restore successful")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Restore error: {str(e)}")
        return False


def list_backups():
    backup_dir = "backups"

    if not os.path.exists(backup_dir):
        logger.info("No backups found")
        return []

    backups = sorted(Path(backup_dir).glob("*.dump"), reverse=True)

    if not backups:
        logger.info("No backups found")
        return []

    logger.info("=" * 60)
    logger.info("Available backups:")
    logger.info("=" * 60)

    for i, backup_file in enumerate(backups, 1):
        size = os.path.getsize(backup_file) / (1024 * 1024)
        mtime = datetime.fromtimestamp(os.path.getmtime(backup_file))
        logger.info(f"{i}. {backup_file.name}")
        logger.info(f"   Size: {size:.2f} MB | Date: {mtime.strftime('%Y-%m-%d %H:%M:%S')}")

    logger.info("=" * 60)
    return backups


def main():
    import sys

    print("Database Backup Tool")

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "backup":
            success = backup_database()
            return 0 if success else 1

        elif command == "restore":
            if len(sys.argv) < 3:
                logger.error("Please specify backup file")
                logger.info("Usage: python backup_tool.py restore <backup_file>")
                return 1

            backup_file = sys.argv[2]
            success = restore_database(backup_file)
            return 0 if success else 1

        elif command == "list":
            list_backups()
            return 0

        else:
            logger.error(f"Unknown command: {command}")
            logger.info("Available: backup, restore, list")
            return 1
    else:
        logger.info("Running default: backup\n")
        success = backup_database()

        logger.info("""
Usage:
  python backup_tool.py backup                  # backup database
  python backup_tool.py restore <backup_file>   # restore from backup
  python backup_tool.py list                    # list backups
        """)

        return 0 if success else 1


if __name__ == "__main__":
    import sys
    exit_code = main()
    sys.exit(exit_code)
