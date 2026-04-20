"""Tests for project KPI metric exports."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.db import (
    get_connection,
    initialize_database,
    insert_audit_event,
    insert_pipeline_run_summary,
    insert_product_record,
)
from price_tracker.models import ProductRecord
from price_tracker.reporting import build_project_metrics, export_project_metrics_json
from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history


def _seed_metrics_data(db_path: Path) -> None:
    """Insert deterministic rows for KPI export tests."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)

        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=100.0,
                currency="USD",
                scraped_at="2026-04-10T10:00:00+00:00",
            ),
        )
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-b",
                product_name="Item B",
                price=150.0,
                currency="USD",
                scraped_at="2026-04-17T10:00:00+00:00",
            ),
        )

        insert_audit_event(
            connection=connection,
            run_id="run-1",
            event_time="2026-04-17T10:00:00+00:00",
            level="WARNING",
            event_type="currency_mismatch",
            product_url="https://shop.example/item-a",
            message="Currency warning",
        )
        insert_audit_event(
            connection=connection,
            run_id="run-1",
            event_time="2026-04-17T10:30:00+00:00",
            level="ERROR",
            event_type="request_blocked",
            product_url="https://shop.example/item-b",
            message="Blocked by anti-bot",
        )

        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at="2026-04-17T08:00:00+00:00",
            finished_at="2026-04-17T08:01:00+00:00",
            total_targets=2,
            successful_inserts=2,
            warning_events=1,
            error_events=0,
            status="success",
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-2",
            started_at="2026-04-18T08:00:00+00:00",
            finished_at="2026-04-18T08:01:00+00:00",
            total_targets=2,
            successful_inserts=1,
            warning_events=0,
            error_events=1,
            status="completed_with_errors",
        )
    finally:
        connection.close()


def test_build_project_metrics_computes_expected_values(tmp_path: Path) -> None:
    """Compute deterministic KPI aggregates from query dataframes."""
    db_path: Path = tmp_path / "kpi_metrics.sqlite3"
    _seed_metrics_data(db_path)

    history_data = fetch_price_history(db_path)
    audit_events = fetch_audit_events(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)

    metrics = build_project_metrics(
        history_data=history_data,
        audit_events=audit_events,
        pipeline_runs=pipeline_runs,
    )

    assert metrics["total_price_records"] == 2
    assert metrics["tracked_products"] == 2
    assert metrics["date_span_days"] == 7
    assert metrics["total_pipeline_runs"] == 2
    assert metrics["pipeline_success_rate_percent"] == 50.0
    assert metrics["avg_inserts_per_run"] == 1.5
    assert metrics["avg_errors_per_run"] == 0.5
    assert metrics["total_audit_events"] == 2
    assert metrics["warning_events"] == 1
    assert metrics["error_events"] == 1
    assert metrics["blocked_request_events"] == 1


def test_export_project_metrics_json_writes_file(tmp_path: Path) -> None:
    """Persist KPI metrics to JSON and validate key fields."""
    db_path: Path = tmp_path / "kpi_export.sqlite3"
    output_path: Path = tmp_path / "project_metrics.json"
    _seed_metrics_data(db_path)

    saved_path = export_project_metrics_json(db_path=db_path, output_path=output_path)

    assert saved_path == output_path
    assert output_path.exists()

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["total_price_records"] == 2
    assert payload["pipeline_success_rate_percent"] == 50.0


def test_export_project_metrics_script_end_to_end(tmp_path: Path) -> None:
    """Run metrics export script as subprocess and validate JSON output."""
    db_path: Path = tmp_path / "kpi_script.sqlite3"
    output_path: Path = tmp_path / "project_metrics_script.json"
    _seed_metrics_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "export_project_metrics.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-path",
        str(output_path),
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    assert "Project metrics exported" in result.stdout
    assert output_path.exists()

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["tracked_products"] == 2
