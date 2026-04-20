"""CLI entrypoint for comprehensive project diagnostics."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.doctor import run_project_diagnostics


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for project doctor checks."""
    parser = argparse.ArgumentParser(
        description=(
            "Run project doctor diagnostics: integrity, quality gates, optional "
            "tests, and optional live target validation."
        )
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-path", type=Path, default=None)
    parser.add_argument(
        "--targets-path",
        type=Path,
        default=None,
        help=(
            "Optional JSON targets path. Overrides default data/raw/scrape_targets.json "
            "and PRICE_TRACKER_TARGETS_PATH."
        ),
    )
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--validate-targets-live", action="store_true")
    parser.add_argument("--target-validation-timeout", type=int, default=8)
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run doctor diagnostics and return pass/fail exit code."""
    args = parse_args(argv)

    default_output = PROCESSED_DATA_DIR / (
        "project_doctor_report_"
        + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        + ".json"
    )
    output_path = args.output_path if args.output_path is not None else default_output

    report = run_project_diagnostics(
        db_path=args.db_path,
        output_path=output_path,
        targets_path=args.targets_path,
        run_tests=not args.skip_tests,
        run_live_target_validation=args.validate_targets_live,
        target_validation_timeout=args.target_validation_timeout,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status_text = "PASS" if report["overall_pass"] else "FAIL"
        print(f"Project Doctor: {status_text}")
        print(f"- Report path: {output_path}")
        print(f"- Integrity pass: {report['integrity']['pass']}")
        print(f"- Quality pass: {report['quality']['pass']}")
        print(f"- Tests pass: {report['tests']['pass']}")
        print(f"- Target validation pass: {report['target_validation']['pass']}")

    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
