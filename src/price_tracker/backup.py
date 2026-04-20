"""Database backup and restore helpers for operational safety."""

from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def verify_database_integrity(db_path: Path) -> dict[str, Any]:
    """Run PRAGMA integrity_check and return structured health information.

    Args:
        db_path: SQLite database path.

    Returns:
        Dictionary with pass/fail status and integrity message.

    Raises:
        ValueError: If database file does not exist.
        RuntimeError: If integrity check fails unexpectedly.
    """
    if not db_path.exists():
        raise ValueError(f"Database does not exist: {db_path}")

    try:
        with sqlite3.connect(db_path) as connection:
            row = connection.execute("PRAGMA integrity_check;").fetchone()
    except sqlite3.Error as exc:
        raise RuntimeError(f"Failed to run integrity check for {db_path}: {exc}") from exc

    message = str(row[0]) if row is not None else "unknown"
    return {
        "pass": message.lower() == "ok",
        "message": message,
        "db_path": str(db_path),
    }


def create_database_backup(
    db_path: Path,
    backup_dir: Path,
    timestamp: str | None = None,
) -> Path:
    """Create a timestamped copy of the SQLite database and verify integrity.

    Args:
        db_path: Source SQLite database path.
        backup_dir: Directory where backup file will be created.
        timestamp: Optional timestamp suffix used in backup filename.

    Returns:
        Path to the created backup file.

    Raises:
        ValueError: If source database does not exist.
        RuntimeError: If copy or integrity checks fail.
    """
    if not db_path.exists():
        raise ValueError(f"Database does not exist: {db_path}")

    suffix = timestamp or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    extension = db_path.suffix if db_path.suffix else ".sqlite3"
    backup_file = backup_dir / f"{db_path.stem}_backup_{suffix}{extension}"

    backup_dir.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(db_path, backup_file)
    except OSError as exc:
        raise RuntimeError(f"Failed to create backup at {backup_file}: {exc}") from exc

    source_integrity = verify_database_integrity(db_path)
    backup_integrity = verify_database_integrity(backup_file)
    if not source_integrity["pass"]:
        raise RuntimeError(
            "Source database integrity check failed before backup: "
            f"{source_integrity['message']}"
        )
    if not backup_integrity["pass"]:
        raise RuntimeError(
            "Backup database integrity check failed: "
            f"{backup_integrity['message']}"
        )

    return backup_file


def restore_database_backup(backup_path: Path, db_path: Path) -> Path:
    """Restore the SQLite database from a backup file and verify integrity.

    Args:
        backup_path: Backup file path.
        db_path: Destination database path.

    Returns:
        Path to the restored database.

    Raises:
        ValueError: If backup file does not exist.
        RuntimeError: If restore or integrity check fails.
    """
    if not backup_path.exists():
        raise ValueError(f"Backup does not exist: {backup_path}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(backup_path, db_path)
    except OSError as exc:
        raise RuntimeError(f"Failed to restore backup to {db_path}: {exc}") from exc

    restored_integrity = verify_database_integrity(db_path)
    if not restored_integrity["pass"]:
        raise RuntimeError(
            "Restored database integrity check failed: "
            f"{restored_integrity['message']}"
        )

    return db_path
