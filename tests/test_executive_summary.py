"""Tests for executive summary markdown generation and export."""

from __future__ import annotations

from pathlib import Path

from price_tracker.db import (
    get_connection,
    initialize_database,
    insert_pipeline_run_summary,
    insert_product_record,
)
from price_tracker.models import ProductRecord
from price_tracker.reporting import (
    build_executive_summary_markdown,
    build_project_metrics,
    evaluate_quality_gates,
    export_executive_summary_markdown,
)
from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history


def _seed_summary_data(db_path: Path) -> None:
    """Insert deterministic rows for executive summary tests."""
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
            finished_at="2026-04-20T08:01:00+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
    finally:
        connection.close()


def test_build_executive_summary_markdown_contains_sections(tmp_path: Path) -> None:
    """Render markdown summary with expected section headings."""
    db_path: Path = tmp_path / "exec_sections.sqlite3"
    _seed_summary_data(db_path)

    history = fetch_price_history(db_path)
    audits = fetch_audit_events(db_path)
    runs = fetch_pipeline_runs(db_path)

    metrics = build_project_metrics(history_data=history, audit_events=audits, pipeline_runs=runs)
    gates = evaluate_quality_gates(
        history_data=history,
        pipeline_runs=runs,
        min_success_rate=50.0,
        max_avg_errors_per_run=1.0,
        min_runs=1,
        max_age_hours=72.0,
        min_records=1,
        reference_time="2026-04-20T12:00:00+00:00",
    )

    markdown_text = build_executive_summary_markdown(project_metrics=metrics, quality_gates=gates)

    assert "# E-commerce Price Tracker Executive Summary" in markdown_text
    assert "## Overview" in markdown_text
    assert "## Pipeline Reliability" in markdown_text
    assert "## Quality Gates" in markdown_text


def test_export_executive_summary_markdown_writes_file(tmp_path: Path) -> None:
    """Write executive summary markdown file from SQLite data."""
    db_path: Path = tmp_path / "exec_export.sqlite3"
    output_path: Path = tmp_path / "executive_summary.md"
    _seed_summary_data(db_path)

    saved_path = export_executive_summary_markdown(
        db_path=db_path,
        output_path=output_path,
        min_success_rate=50.0,
        max_avg_errors_per_run=1.0,
        min_runs=1,
        max_age_hours=72.0,
        min_records=1,
        reference_time="2026-04-20T12:00:00+00:00",
    )

    assert saved_path == output_path
    assert output_path.exists()

    content = output_path.read_text(encoding="utf-8")
    assert "Combined gate status" in content
    assert "Tracked products" in content
