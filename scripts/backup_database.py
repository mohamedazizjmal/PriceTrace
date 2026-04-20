"""CLI entrypoint for creating a verified SQLite backup."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.backup import create_database_backup, verify_database_integrity
from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for database backups."""
    parser = argparse.ArgumentParser(
        description="Create a timestamped verified backup of the SQLite database."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=PROCESSED_DATA_DIR / "backups",
    )
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Create database backup and print summary output."""
    args = parse_args(argv)

    backup_path = create_database_backup(
        db_path=args.db_path,
        backup_dir=args.backup_dir,
    )
    integrity = verify_database_integrity(backup_path)

    payload = {
        "backup_path": str(backup_path),
        "integrity": integrity,
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print("Database backup completed:")
        print(f"- backup_path: {backup_path}")
        print(f"- integrity_pass: {integrity['pass']}")
        print(f"- integrity_message: {integrity['message']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
