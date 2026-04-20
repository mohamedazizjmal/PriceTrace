"""CLI entrypoint for final-mile project completion checklist."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import PROCESSED_DATA_DIR, SCRAPE_TARGETS_PATH
from price_tracker.finalize import evaluate_final_mile_checklist


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for final-mile readiness checks."""
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate final-mile completion status for portfolio handoff: "
            "targets, artifacts, and screenshots."
        )
    )
    parser.add_argument("--targets-path", type=Path, default=SCRAPE_TARGETS_PATH)
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument(
        "--screenshots-dir",
        type=Path,
        default=PROJECT_ROOT / "docs" / "screenshots",
    )
    parser.add_argument("--required-screenshots", type=int, default=2)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run final-mile checklist and return pass/fail exit code."""
    args = parse_args(argv)

    report = evaluate_final_mile_checklist(
        targets_path=args.targets_path,
        processed_dir=args.processed_dir,
        screenshots_dir=args.screenshots_dir,
        required_screenshot_count=args.required_screenshots,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status_text = "PASS" if report["overall_pass"] else "INCOMPLETE"
        print(f"Final Mile Checklist: {status_text}")
        for check in report["checks"]:
            check_status = "PASS" if check["pass"] else "FAIL"
            print(f"- {check['name']}: {check_status}")
            for detail in check["details"]:
                print(f"  - {detail}")

        if report["missing_items"]:
            print("Remaining items:")
            for item in report["missing_items"]:
                print(f"- {item}")

    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
