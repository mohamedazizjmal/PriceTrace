"""Tests for comprehensive diagnostics helpers."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from price_tracker.db import initialize_database, insert_pipeline_run_summary, insert_product_record
from price_tracker.doctor import run_project_diagnostics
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


def test_run_project_diagnostics_pass_without_tests(tmp_path: Path) -> None:
    """Diagnostics should pass with healthy DB and skipped tests."""
    db_path = tmp_path / "tracker.db"
    _seed_minimal_healthy_data(db_path)

    report = run_project_diagnostics(
        db_path=db_path,
        output_path=tmp_path / "doctor_report.json",
        run_tests=False,
        run_live_target_validation=False,
        min_runs=1,
    )

    assert report["overall_pass"] is True
    assert report["integrity"]["pass"] is True
    assert report["quality"]["pass"] is True
    assert report["tests"]["pass"] is True
    assert report["target_validation"]["enabled"] is False


def test_run_project_diagnostics_fails_quality_threshold(tmp_path: Path) -> None:
    """Diagnostics should fail when quality thresholds are too strict."""
    db_path = tmp_path / "tracker.db"
    _seed_minimal_healthy_data(db_path)

    report = run_project_diagnostics(
        db_path=db_path,
        run_tests=False,
        run_live_target_validation=False,
        min_success_rate=101.0,
    )

    assert report["overall_pass"] is False
    assert report["quality"]["pass"] is False
    assert report["quality"]["reliability"]["success_rate_percent"] == 100.0


def test_run_project_diagnostics_writes_json(tmp_path: Path) -> None:
    """Diagnostics should write a valid JSON report file when requested."""
    db_path = tmp_path / "tracker.db"
    _seed_minimal_healthy_data(db_path)
    output_path = tmp_path / "doctor_report.json"

    run_project_diagnostics(
        db_path=db_path,
        output_path=output_path,
        run_tests=False,
        run_live_target_validation=False,
    )

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert "generated_at_utc" in payload
    assert "integrity" in payload
    assert "quality" in payload
    assert "tests" in payload
    assert "target_validation" in payload
