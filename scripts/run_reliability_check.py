"""CLI entrypoint for reliability threshold checks on pipeline runs."""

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
from price_tracker.queries import fetch_pipeline_runs
from price_tracker.reporting import evaluate_reliability_alerts


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for reliability checks."""
    parser = argparse.ArgumentParser(
        description="Evaluate pipeline reliability against configurable thresholds."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help="Path to the SQLite database file.",
    )
    parser.add_argument(
        "--min-success-rate",
        type=float,
        default=80.0,
        help="Minimum acceptable success rate percentage.",
    )
    parser.add_argument(
        "--max-avg-errors",
        type=float,
        default=1.0,
        help="Maximum acceptable average errors per run.",
    )
    parser.add_argument(
        "--min-runs",
        type=int,
        default=5,
        help="Minimum number of runs required for strict evaluation.",
    )
    parser.add_argument(
        "--last-n-runs",
        type=int,
        default=None,
        help="Optionally evaluate only the most recent N runs.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output instead of plain text.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run reliability checks and return a process exit code."""
    args = parse_args(argv)

    pipeline_runs = fetch_pipeline_runs(args.db_path)
    if args.last_n_runs is not None and args.last_n_runs > 0:
        pipeline_runs = pipeline_runs.head(args.last_n_runs).copy()

    result = evaluate_reliability_alerts(
        pipeline_runs=pipeline_runs,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status_text = "PASS" if result["pass"] else "FAIL"
        print(f"Reliability Check: {status_text}")
        print(
            "Summary: "
            f"runs={result['total_runs']}, "
            f"success_rate={result['success_rate_percent']:.2f}%, "
            f"avg_errors={result['avg_errors_per_run']:.2f}"
        )
        if result["reasons"]:
            print("Reasons:")
            for reason in result["reasons"]:
                print(f"- {reason}")

    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
