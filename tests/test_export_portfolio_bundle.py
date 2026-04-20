"""Tests for one-command portfolio bundle export script."""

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


def _seed_bundle_data(db_path: Path) -> None:
    """Insert deterministic rows for bundle export testing."""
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
                scraped_at="2026-04-19T10:00:00+00:00",
            ),
        )
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=105.0,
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


def test_export_portfolio_bundle_script_writes_manifest_and_outputs(tmp_path: Path) -> None:
    """Create weekly report, metrics, and quality-gates files plus manifest."""
    db_path: Path = tmp_path / "bundle.sqlite3"
    output_dir: Path = tmp_path / "bundle_out"
    _seed_bundle_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "export_portfolio_bundle.py"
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
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    assert "Portfolio bundle exported" in result.stdout

    manifest_files = list(output_dir.glob("portfolio_bundle_manifest_*.json"))
    assert len(manifest_files) == 1

    manifest = json.loads(manifest_files[0].read_text(encoding="utf-8"))
    outputs = manifest["outputs"]
    weekly_path = Path(outputs["weekly_report_csv"])
    metrics_path = Path(outputs["project_metrics_json"])
    gates_path = Path(outputs["quality_gates_json"])

    assert weekly_path.exists()
    assert metrics_path.exists()
    assert gates_path.exists()


def test_export_portfolio_bundle_script_strict_quality_fails_when_gates_fail(
    tmp_path: Path,
) -> None:
    """Return non-zero exit code in strict mode when quality gates fail."""
    db_path: Path = tmp_path / "bundle_strict.sqlite3"
    output_dir: Path = tmp_path / "bundle_strict_out"
    _seed_bundle_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "export_portfolio_bundle.py"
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
        "--strict-quality",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 1
    assert "quality gates failed" in result.stdout.lower()
