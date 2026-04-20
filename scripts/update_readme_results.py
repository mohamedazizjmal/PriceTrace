"""Update README results snapshot from current SQLite metrics."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH
from price_tracker.presentation import update_readme_results_snapshot


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for README results updates."""
    parser = argparse.ArgumentParser(
        description="Refresh README results snapshot from current database metrics."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--readme-path", type=Path, default=PROJECT_ROOT / "README.md")
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Compute metrics and update README snapshot section."""
    args = parse_args(argv)

    updated_path = update_readme_results_snapshot(
        db_path=args.db_path,
        readme_path=args.readme_path,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    print(f"README results snapshot updated: {updated_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
