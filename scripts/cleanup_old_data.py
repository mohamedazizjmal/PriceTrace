"""CLI entrypoint for retention-based SQLite cleanup."""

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
from price_tracker.maintenance import purge_old_data


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for data retention cleanup."""
    parser = argparse.ArgumentParser(
        description="Delete old SQLite records using a retention window."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--keep-days", type=int, default=90)
    parser.add_argument(
        "--vacuum",
        action="store_true",
        help="Run VACUUM after deletions to reclaim file space.",
    )
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run retention cleanup and print summary output."""
    args = parse_args(argv)
    summary = purge_old_data(
        db_path=args.db_path,
        keep_days=args.keep_days,
        vacuum=args.vacuum,
    )

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print("Retention cleanup completed:")
        print(f"- cutoff_utc: {summary['cutoff_utc']}")
        print(f"- deleted.price_history: {summary['deleted']['price_history']}")
        print(f"- deleted.audit_events: {summary['deleted']['audit_events']}")
        print(f"- deleted.pipeline_runs: {summary['deleted']['pipeline_runs']}")
        print(f"- remaining.price_history: {summary['remaining']['price_history']}")
        print(f"- remaining.audit_events: {summary['remaining']['audit_events']}")
        print(f"- remaining.pipeline_runs: {summary['remaining']['pipeline_runs']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
