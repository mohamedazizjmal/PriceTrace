"""Tests for release-readiness orchestration script."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.db import (
    get_connection,
    initialize_database,
    insert_pipeline_run_summary,
    insert_product_record,
)
from price_tracker.models import ProductRecord


def _seed_release_data(db_path: Path) -> None:
    """Insert deterministic rows for release-readiness checks."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=100.0,
                currency="USD",
                scraped_at="2026-04-20T09:00:00+00:00",
            ),
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at="2026-04-20T08:00:00+00:00",
            finished_at="2026-04-20T08:02:00+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
    finally:
        connection.close()


def test_run_release_readiness_passes_with_healthy_data(tmp_path: Path) -> None:
    """Return success when tests are skipped and quality gates pass."""
    db_path: Path = tmp_path / "release_pass.sqlite3"
    output_dir: Path = tmp_path / "release_bundle"
    _seed_release_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_release_readiness.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-dir",
        str(output_dir),
        "--min-success-rate",
        "50",
        "--max-avg-errors",
        "1.0",
        "--min-runs",
        "1",
        "--max-age-hours",
        "48",
        "--min-records",
        "1",
        "--skip-tests",
        "--json",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["release_ready"] is True
    assert payload["tests"]["pass"] is True
    assert payload["quality"]["pass"] is True
    assert payload["target_validation"]["enabled"] is False
    assert payload["target_validation"]["pass"] is True
    assert payload["target_validation"]["summary"] is None


def test_run_release_readiness_fails_when_quality_fails(tmp_path: Path) -> None:
    """Return failure when strict quality thresholds are not met."""
    db_path: Path = tmp_path / "release_fail.sqlite3"
    output_dir: Path = tmp_path / "release_bundle_fail"
    _seed_release_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_release_readiness.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-dir",
        str(output_dir),
        "--min-success-rate",
        "99",
        "--max-avg-errors",
        "0.0",
        "--min-runs",
        "5",
        "--max-age-hours",
        "1",
        "--min-records",
        "10",
        "--skip-tests",
        "--json",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["release_ready"] is False
    assert payload["quality"]["pass"] is False
    assert payload["target_validation"]["enabled"] is False
