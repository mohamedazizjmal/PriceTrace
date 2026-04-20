"""CLI entrypoint to evaluate reliability and freshness gates together."""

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
from price_tracker.queries import fetch_pipeline_runs, fetch_price_history
from price_tracker.reporting import evaluate_quality_gates


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for combined quality checks."""
    parser = argparse.ArgumentParser(
        description="Run reliability and freshness quality gates against SQLite data."
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run all quality gates and return pass/fail exit code."""
    args = parse_args(argv)

    history_data = fetch_price_history(args.db_path)
    pipeline_runs = fetch_pipeline_runs(args.db_path)

    result = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "PASS" if result["pass"] else "FAIL"
        print(f"Quality Gates: {status}")
        print(
            "Reliability: "
            f"pass={result['reliability']['pass']}, "
            f"success_rate={result['reliability']['success_rate_percent']:.2f}%, "
            f"avg_errors={result['reliability']['avg_errors_per_run']:.2f}"
        )
        print(
            "Freshness: "
            f"pass={result['freshness']['pass']}, "
            f"records={result['freshness']['total_records']}, "
            f"age_hours={result['freshness']['data_age_hours']}"
        )
        if result["failure_reasons"]:
            print("Failure reasons:")
            for reason in result["failure_reasons"]:
                print(f"- {reason}")

    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
