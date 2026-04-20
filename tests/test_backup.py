"""Tests for database backup and restore helpers and scripts."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.backup import create_database_backup, restore_database_backup
from price_tracker.db import get_connection, initialize_database, insert_product_record
from price_tracker.models import ProductRecord
from price_tracker.queries import fetch_price_history


def _seed_backup_data(db_path: Path) -> None:
    """Insert deterministic data for backup/restore tests."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=123.45,
                currency="USD",
                scraped_at="2026-04-20T09:00:00+00:00",
            ),
        )
    finally:
        connection.close()


def test_create_database_backup_creates_file(tmp_path: Path) -> None:
    """Create timestamped backup and keep source data intact."""
    db_path: Path = tmp_path / "source.sqlite3"
    backup_dir: Path = tmp_path / "backups"
    _seed_backup_data(db_path)

    backup_path = create_database_backup(db_path=db_path, backup_dir=backup_dir, timestamp="fixed")

    assert backup_path.exists()
    assert "fixed" in backup_path.name


def test_restore_database_backup_recovers_data(tmp_path: Path) -> None:
    """Restore database from backup and verify expected records exist."""
    source_db: Path = tmp_path / "source.sqlite3"
    restore_db: Path = tmp_path / "restored.sqlite3"
    backup_dir: Path = tmp_path / "backups"
    _seed_backup_data(source_db)

    backup_path = create_database_backup(db_path=source_db, backup_dir=backup_dir, timestamp="fixed")
    restore_database_backup(backup_path=backup_path, db_path=restore_db)

    history = fetch_price_history(restore_db)
    assert len(history) == 1
    assert history.iloc[0]["product_name"] == "Item A"


def test_backup_and_restore_scripts_json_output(tmp_path: Path) -> None:
    """Run backup and restore CLI scripts and verify JSON outputs."""
    source_db: Path = tmp_path / "source.sqlite3"
    restore_db: Path = tmp_path / "restored.sqlite3"
    backup_dir: Path = tmp_path / "backups"
    _seed_backup_data(source_db)

    backup_script = Path(__file__).resolve().parents[1] / "scripts" / "backup_database.py"
    backup_command = [
        sys.executable,
        str(backup_script),
        "--db-path",
        str(source_db),
        "--backup-dir",
        str(backup_dir),
        "--json",
    ]
    backup_result = subprocess.run(backup_command, check=True, capture_output=True, text=True)
    backup_payload = json.loads(backup_result.stdout)

    backup_path = Path(backup_payload["backup_path"])
    assert backup_path.exists()
    assert backup_payload["integrity"]["pass"] is True

    restore_script = Path(__file__).resolve().parents[1] / "scripts" / "restore_database.py"
    restore_command = [
        sys.executable,
        str(restore_script),
        "--backup-path",
        str(backup_path),
        "--db-path",
        str(restore_db),
        "--json",
    ]
    restore_result = subprocess.run(restore_command, check=True, capture_output=True, text=True)
    restore_payload = json.loads(restore_result.stdout)

    assert Path(restore_payload["restored_path"]).exists()
    assert restore_payload["integrity"]["pass"] is True
