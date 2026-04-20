"""Run tests plus quality-gated bundle export in one release-readiness command."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.reporting import export_portfolio_bundle
from price_tracker.target_validation import validate_targets_live
from price_tracker.targets import get_scrape_targets


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for release-readiness checks."""
    parser = argparse.ArgumentParser(
        description=(
            "Run test suite, export portfolio bundle, and return final "
            "release-readiness pass/fail status."
        )
    )
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DATA_DIR)
    parser.add_argument(
        "--targets-path",
        type=Path,
        default=None,
        help=(
            "Optional JSON targets path. Overrides default data/raw/scrape_targets.json "
            "and PRICE_TRACKER_TARGETS_PATH."
        ),
    )
    parser.add_argument("--min-success-rate", type=float, default=80.0)
    parser.add_argument("--max-avg-errors", type=float, default=1.0)
    parser.add_argument("--min-runs", type=int, default=5)
    parser.add_argument("--max-age-hours", type=float, default=26.0)
    parser.add_argument("--min-records", type=int, default=1)
    parser.add_argument(
        "--validate-targets-live",
        action="store_true",
        help="Run live fetch+parse validation for configured targets.",
    )
    parser.add_argument(
        "--target-validation-timeout",
        type=int,
        default=8,
        help="Timeout in seconds per target during live validation.",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip pytest execution (useful if tests already ran in the same job).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    return parser.parse_args(argv)


def run_test_suite() -> tuple[bool, int, str]:
    """Execute pytest and return status, exit code, and captured output."""
    command: list[str] = [sys.executable, "-m", "pytest", "-q"]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    combined_output = "\n".join(
        part for part in [result.stdout.strip(), result.stderr.strip()] if part
    )
    return result.returncode == 0, int(result.returncode), combined_output


def main(argv: list[str] | None = None) -> int:
    """Run readiness workflow and return pass/fail process exit code."""
    args = parse_args(argv)

    if args.skip_tests:
        tests_pass = True
        tests_exit_code = 0
        tests_output = "Skipped pytest by --skip-tests."
    else:
        tests_pass, tests_exit_code, tests_output = run_test_suite()

    manifest = export_portfolio_bundle(
        db_path=args.db_path,
        output_dir=args.output_dir,
        min_success_rate=args.min_success_rate,
        max_avg_errors_per_run=args.max_avg_errors,
        min_runs=args.min_runs,
        max_age_hours=args.max_age_hours,
        min_records=args.min_records,
    )
    quality_pass = bool(manifest["quality_pass"])

    target_validation_enabled: bool = bool(args.validate_targets_live)
    target_validation_pass: bool = True
    target_validation_summary: dict[str, object] | None = None
    if target_validation_enabled:
        target_validation_summary = validate_targets_live(
            targets=get_scrape_targets(config_path=args.targets_path),
            timeout_seconds=args.target_validation_timeout,
        )
        target_validation_pass = bool(target_validation_summary["overall_pass"])

    release_ready = bool(tests_pass and quality_pass and target_validation_pass)

    payload = {
        "release_ready": release_ready,
        "tests": {
            "pass": tests_pass,
            "exit_code": tests_exit_code,
            "output": tests_output,
        },
        "quality": {
            "pass": quality_pass,
        },
        "target_validation": {
            "enabled": target_validation_enabled,
            "pass": target_validation_pass,
            "summary": target_validation_summary,
        },
        "manifest_path": manifest["manifest_path"],
        "outputs": manifest["outputs"],
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        status_text = "PASS" if release_ready else "FAIL"
        print(f"Release Readiness: {status_text}")
        print(
            "Tests: "
            f"pass={tests_pass}, "
            f"exit_code={tests_exit_code}"
        )
        print(f"Quality gates: pass={quality_pass}")
        if target_validation_enabled:
            print(f"Live target validation: pass={target_validation_pass}")
            if target_validation_summary is not None:
                print(
                    "Target validation summary: "
                    f"total={target_validation_summary['total_targets']}, "
                    f"passed={target_validation_summary['passed_targets']}, "
                    f"failed={target_validation_summary['failed_targets']}"
                )
        print(f"Manifest: {manifest['manifest_path']}")
        if not tests_pass:
            print("Test output:")
            print(tests_output)

    return 0 if release_ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
