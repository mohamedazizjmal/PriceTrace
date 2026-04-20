"""CLI entrypoint for checking price data freshness thresholds."""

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
from price_tracker.queries import fetch_price_history
from price_tracker.reporting import evaluate_data_freshness


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for freshness checks."""
    parser = argparse.ArgumentParser(
        description="Evaluate whether latest scraped data is fresh enough."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help="Path to the SQLite database file.",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=26.0,
        help="Maximum acceptable age for the latest scrape in hours.",
    )
    parser.add_argument(
        "--min-records",
        type=int,
        default=1,
        help="Minimum required number of price history records.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output instead of plain text.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run freshness checks and return a process exit code."""
    args = parse_args(argv)
    history_data = fetch_price_history(args.db_path)

    result = evaluate_data_freshness(
        history_data=history_data,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status_text = "PASS" if result["pass"] else "FAIL"
        print(f"Freshness Check: {status_text}")
        print(
            "Summary: "
            f"records={result['total_records']}, "
            f"latest_scrape_at={result['latest_scrape_at']}, "
            f"age_hours={result['data_age_hours']}"
        )
        if result["reasons"]:
            print("Reasons:")
            for reason in result["reasons"]:
                print(f"- {reason}")

    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
