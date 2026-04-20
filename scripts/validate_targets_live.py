"""CLI entrypoint to perform live scrape target validation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.target_validation import validate_targets_live
from price_tracker.targets import get_scrape_targets


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for live target validation."""
    parser = argparse.ArgumentParser(
        description="Validate configured scrape targets using live fetch + parse checks."
    )
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=15,
        help="Timeout in seconds per target request.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    parser.add_argument(
        "--targets-path",
        type=Path,
        default=None,
        help=(
            "Optional JSON targets path. Overrides default data/raw/scrape_targets.json "
            "and PRICE_TRACKER_TARGETS_PATH."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run live target validation and return pass/fail exit code."""
    args = parse_args(argv)
    targets = get_scrape_targets(config_path=args.targets_path)

    summary = validate_targets_live(
        targets=targets,
        timeout_seconds=args.timeout_seconds,
    )

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        status = "PASS" if summary["overall_pass"] else "FAIL"
        print(f"Live Target Validation: {status}")
        print(
            "Summary: "
            f"total={summary['total_targets']}, "
            f"passed={summary['passed_targets']}, "
            f"failed={summary['failed_targets']}"
        )
        for result in summary["results"]:
            print(f"- {result['product_url']}: {result['status']}")
            if result["error"]:
                print(f"  error: {result['error']}")
            if result["warnings"]:
                print(f"  warnings: {result['warnings']}")

    return 0 if summary["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
