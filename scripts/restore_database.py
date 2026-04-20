"""CLI entrypoint for restoring SQLite database from backup."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.backup import restore_database_backup, verify_database_integrity
from price_tracker.config import DB_PATH


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for database restore."""
    parser = argparse.ArgumentParser(
        description="Restore SQLite database from a backup file."
    )
    parser.add_argument("--backup-path", type=Path, required=True)
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Restore database from backup and print summary output."""
    args = parse_args(argv)

    restored_path = restore_database_backup(
        backup_path=args.backup_path,
        db_path=args.db_path,
    )
    integrity = verify_database_integrity(restored_path)

    payload = {
        "restored_path": str(restored_path),
        "integrity": integrity,
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print("Database restore completed:")
        print(f"- restored_path: {restored_path}")
        print(f"- integrity_pass: {integrity['pass']}")
        print(f"- integrity_message: {integrity['message']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
