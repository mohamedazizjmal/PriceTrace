"""End-to-end showcase orchestration helpers."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from price_tracker.demo_data import seed_demo_dataset
from price_tracker.reporting import export_executive_summary_markdown, export_portfolio_bundle


def run_end_to_end_showcase(
    db_path: Path,
    output_dir: Path,
    demo_days: int = 14,
    demo_products: int = 3,
    run_tests: bool = True,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
) -> dict[str, Any]:
    """Run a full showcase flow: seed demo data, validate readiness, export summary.

    Args:
        db_path: SQLite database path.
        output_dir: Directory where generated artifacts are stored.
        demo_days: Number of synthetic history days to seed.
        demo_products: Number of synthetic products to seed.
        run_tests: Whether to run pytest as part of readiness signal.
        min_success_rate: Quality threshold for success rate.
        max_avg_errors_per_run: Quality threshold for average errors.
        min_runs: Quality threshold for minimum pipeline runs.
        max_age_hours: Quality threshold for data freshness.
        min_records: Quality threshold for minimum records.

    Returns:
        Dictionary summarizing readiness status and generated artifacts.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    seeded_summary = seed_demo_dataset(
        db_path=db_path,
        days=demo_days,
        products_count=demo_products,
        reset_existing=True,
    )

    if run_tests:
        tests_pass, tests_exit_code, tests_output = _run_pytest()
    else:
        tests_pass = True
        tests_exit_code = 0
        tests_output = "Skipped pytest by configuration."

    bundle_manifest = export_portfolio_bundle(
        db_path=db_path,
        output_dir=output_dir,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
    )

    summary_output_path = output_dir / (
        "executive_summary_"
        + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        + ".md"
    )
    export_executive_summary_markdown(
        db_path=db_path,
        output_path=summary_output_path,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
    )

    quality_pass: bool = bool(bundle_manifest["quality_pass"])
    release_ready: bool = bool(tests_pass and quality_pass)

    return {
        "release_ready": release_ready,
        "seeded": seeded_summary,
        "tests": {
            "pass": tests_pass,
            "exit_code": tests_exit_code,
            "output": tests_output,
        },
        "quality": {
            "pass": quality_pass,
        },
        "bundle_manifest_path": bundle_manifest["manifest_path"],
        "bundle_outputs": bundle_manifest["outputs"],
        "executive_summary_path": str(summary_output_path),
    }


def _run_pytest() -> tuple[bool, int, str]:
    """Run pytest and return pass/fail status with output."""
    command: list[str] = [sys.executable, "-m", "pytest", "-q"]
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    combined_output = "\n".join(
        part for part in [result.stdout.strip(), result.stderr.strip()] if part
    )
    return result.returncode == 0, int(result.returncode), combined_output
