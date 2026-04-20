"""Subprocess tests for project doctor CLI script."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from price_tracker.db import initialize_database, insert_pipeline_run_summary, insert_product_record
from price_tracker.models import ProductRecord


def _seed_minimal_healthy_data(db_path: Path) -> None:
    """Seed one fresh snapshot and one successful run for strict checks."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as connection:
        initialize_database(connection)
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://example.com/product",
                product_name="Sample Product",
                price=99.0,
                currency="USD",
                scraped_at=now_iso,
            ),
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at=now_iso,
            finished_at=now_iso,
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )


def test_run_project_doctor_json_output(tmp_path: Path) -> None:
    """CLI should output JSON and return success for healthy checks."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "run_project_doctor.py"
    db_path = tmp_path / "tracker.db"
    _seed_minimal_healthy_data(db_path)

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--db-path",
            str(db_path),
            "--skip-tests",
            "--min-runs",
            "1",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["integrity"]["pass"] is True
    assert payload["quality"]["pass"] is True
    assert payload["overall_pass"] is True


def test_run_project_doctor_fails_on_thresholds(tmp_path: Path) -> None:
    """CLI should return non-zero when diagnostics fail quality gates."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "run_project_doctor.py"
    db_path = tmp_path / "tracker.db"
    _seed_minimal_healthy_data(db_path)

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--db-path",
            str(db_path),
            "--skip-tests",
            "--min-success-rate",
            "101",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["overall_pass"] is False
    assert payload["quality"]["pass"] is False
