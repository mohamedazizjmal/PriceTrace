"""Generate a full portfolio artifact bundle in one command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.reporting import export_portfolio_bundle


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for portfolio bundle export."""
    parser = argparse.ArgumentParser(
        description="Export weekly report, project metrics, and quality gates together."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument(
        "--strict-quality",
        action="store_true",
        help="Return a non-zero exit code when quality gates fail.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Create bundle outputs and write a manifest JSON."""
    args = parse_args(argv)
    manifest = export_portfolio_bundle(
        db_path=args.db_path,
        output_dir=args.output_dir,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    print("Portfolio bundle exported:")
    print(f"- Weekly report: {manifest['outputs']['weekly_report_csv']}")
    print(f"- Project metrics: {manifest['outputs']['project_metrics_json']}")
    print(f"- Quality gates: {manifest['outputs']['quality_gates_json']}")
    print(f"- Manifest: {manifest['manifest_path']}")

    if args.strict_quality and not manifest["quality_pass"]:
        print("Bundle export completed, but quality gates failed.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
