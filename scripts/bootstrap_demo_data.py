"""CLI entrypoint for seeding deterministic demo data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH
from price_tracker.demo_data import seed_demo_dataset


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for demo seeding."""
    parser = argparse.ArgumentParser(
        description="Seed deterministic demo data for dashboard and analytics previews."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--products", type=int, default=3)
    parser.add_argument(
        "--keep-existing",
        action="store_true",
        help="Do not clear existing data before inserting demo rows.",
    )
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Seed demo data and print summary output."""
    args = parse_args(argv)
    summary = seed_demo_dataset(
        db_path=args.db_path,
        days=args.days,
        products_count=args.products,
        reset_existing=not args.keep_existing,
    )

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print("Demo data seeded:")
        print(f"- price_history rows: {summary['price_history_rows']}")
        print(f"- pipeline_runs rows: {summary['pipeline_runs_rows']}")
        print(f"- audit_events rows: {summary['audit_events_rows']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
