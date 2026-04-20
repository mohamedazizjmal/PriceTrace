"""CLI entrypoint to export a markdown executive summary."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.reporting import export_executive_summary_markdown


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for executive summary export."""
    parser = argparse.ArgumentParser(
        description="Export an executive markdown summary from current project data."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-path", type=Path, default=None)
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Export markdown executive summary and print file path."""
    args = parse_args(argv)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    default_output = PROCESSED_DATA_DIR / f"executive_summary_{timestamp}.md"
    output_path = args.output_path if args.output_path is not None else default_output

    saved_path = export_executive_summary_markdown(
        db_path=args.db_path,
        output_path=output_path,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )
    print(f"Executive summary exported: {saved_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
