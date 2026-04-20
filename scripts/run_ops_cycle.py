"""CLI entrypoint for a full operational maintenance/reporting cycle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.ops import run_ops_cycle


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for ops cycle execution."""
    parser = argparse.ArgumentParser(
        description=(
            "Run one operational cycle: backup, optional cleanup, bundle export, "
            "executive summary, and optional README snapshot refresh."
        )
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--readme-path", type=Path, default=PROJECT_ROOT / "README.md")
    parser.add_argument("--keep-days", type=int, default=90)
    parser.add_argument("--skip-cleanup", action="store_true")
    parser.add_argument("--skip-readme-update", action="store_true")
    parser.add_argument("--no-rollback", action="store_true")
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Execute operations cycle and return success/failure exit code."""
    args = parse_args(argv)

    result = run_ops_cycle(
        db_path=args.db_path,
        output_dir=args.output_dir,
        readme_path=args.readme_path,
        keep_days=args.keep_days,
        run_cleanup=not args.skip_cleanup,
        update_readme=not args.skip_readme_update,
        rollback_on_failure=not args.no_rollback,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status_text = "PASS" if result["success"] else "FAIL"
        print(f"Ops Cycle: {status_text}")
        print(f"- backup_path: {result['backup_path']}")
        print(f"- cleanup_ran: {result['cleanup'] is not None}")
        print(f"- readme_updated: {result['readme_updated']}")
        print(f"- rollback_applied: {result['rollback_applied']}")
        if result["bundle"] is not None:
            print(f"- bundle_manifest: {result['bundle']['manifest_path']}")
        if result["executive_summary_path"] is not None:
            print(f"- executive_summary: {result['executive_summary_path']}")
        if result["error"] is not None:
            print(f"- error: {result['error']}")

    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
