"""CLI entrypoint for one-command end-to-end project showcase."""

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
from price_tracker.showcase import run_end_to_end_showcase


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for end-to-end showcase flow."""
    parser = argparse.ArgumentParser(
        description=(
            "Run full showcase flow: seed demo data, run readiness checks, "
            "and export portfolio artifacts."
        )
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument("--demo-days", type=int, default=14)
    parser.add_argument("--demo-products", type=int, default=3)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Execute showcase flow and return release-style pass/fail exit code."""
    args = parse_args(argv)
    result = run_end_to_end_showcase(
        db_path=args.db_path,
        output_dir=args.output_dir,
        demo_days=args.demo_days,
        demo_products=args.demo_products,
        run_tests=not args.skip_tests,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status_text = "PASS" if result["release_ready"] else "FAIL"
        print(f"End-to-End Showcase: {status_text}")
        print(f"- Seeded price_history rows: {result['seeded']['price_history_rows']}")
        print(f"- Seeded pipeline_runs rows: {result['seeded']['pipeline_runs_rows']}")
        print(f"- Seeded audit_events rows: {result['seeded']['audit_events_rows']}")
        print(f"- Tests pass: {result['tests']['pass']}")
        print(f"- Quality pass: {result['quality']['pass']}")
        print(f"- Bundle manifest: {result['bundle_manifest_path']}")
        print(f"- Executive summary: {result['executive_summary_path']}")

    return 0 if result["release_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
