"""Comprehensive project diagnostics helpers."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from price_tracker.backup import verify_database_integrity
from price_tracker.queries import fetch_pipeline_runs, fetch_price_history
from price_tracker.reporting import evaluate_quality_gates
from price_tracker.target_validation import validate_targets_live
from price_tracker.targets import get_scrape_targets


def run_project_diagnostics(
    db_path: Path,
    output_path: Path | None = None,
    targets_path: Path | None = None,
    run_tests: bool = True,
    run_live_target_validation: bool = False,
    target_validation_timeout: int = 8,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
) -> dict[str, Any]:
    """Run comprehensive diagnostics and optionally persist JSON output.

    Args:
        db_path: SQLite database path.
        output_path: Optional JSON output path for diagnostics report.
        run_tests: Whether to execute pytest.
        targets_path: Optional JSON targets path for live validation checks.
        run_live_target_validation: Whether to validate live targets.
        target_validation_timeout: Timeout per target when live validation is enabled.
        min_success_rate: Reliability gate threshold.
        max_avg_errors_per_run: Reliability gate threshold.
        min_runs: Minimum run count threshold.
        max_age_hours: Freshness gate threshold.
        min_records: Minimum records threshold.

    Returns:
        Dictionary with diagnostics checks and overall pass/fail status.
    """
    integrity = verify_database_integrity(db_path)

    history_data = fetch_price_history(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)
    quality = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
    )

    if run_tests:
        tests_pass, tests_exit_code, tests_output = _run_pytest()
    else:
        tests_pass = True
        tests_exit_code = 0
        tests_output = "Skipped pytest by configuration."

    if run_live_target_validation:
        target_validation = validate_targets_live(
            targets=get_scrape_targets(config_path=targets_path),
            timeout_seconds=target_validation_timeout,
        )
        target_validation_pass = bool(target_validation["overall_pass"])
    else:
        target_validation = None
        target_validation_pass = True

    overall_pass = bool(
        integrity["pass"]
        and quality["pass"]
        and tests_pass
        and target_validation_pass
    )

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "overall_pass": overall_pass,
        "integrity": integrity,
        "quality": quality,
        "tests": {
            "pass": tests_pass,
            "exit_code": tests_exit_code,
            "output": tests_output,
        },
        "target_validation": {
            "enabled": run_live_target_validation,
            "pass": target_validation_pass,
            "summary": target_validation,
        },
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def _run_pytest() -> tuple[bool, int, str]:
    """Execute pytest and return pass state, exit code, and output text."""
    command: list[str] = [sys.executable, "-m", "pytest", "-q"]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    output = "\n".join(part for part in [result.stdout.strip(), result.stderr.strip()] if part)
    return result.returncode == 0, int(result.returncode), output
