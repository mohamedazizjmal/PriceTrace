"""Tests for retention-based maintenance helpers and CLI."""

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
from price_tracker.maintenance import purge_old_data
from price_tracker.models import ProductRecord
from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history


def _seed_retention_data(db_path: Path) -> None:
    """Insert old and recent records to test retention behavior."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/old",
                product_name="Old Item",
                price=50.0,
                currency="USD",
                scraped_at="2026-04-01T09:00:00+00:00",
            ),
        )
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/new",
                product_name="New Item",
                price=70.0,
                currency="USD",
                scraped_at="2026-04-20T09:00:00+00:00",
            ),
        )

        insert_audit_event(
            connection=connection,
            run_id="run-old",
            event_time="2026-04-01T09:01:00+00:00",
            level="WARNING",
            event_type="currency_mismatch",
            product_url="https://shop.example/old",
            message="Old warning",
        )
        insert_audit_event(
            connection=connection,
            run_id="run-new",
            event_time="2026-04-20T09:01:00+00:00",
            level="INFO",
            event_type="unchanged_price_skipped",
            product_url="https://shop.example/new",
            message="Recent info",
        )

        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-old",
            started_at="2026-04-01T09:00:00+00:00",
            finished_at="2026-04-01T09:02:00+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=1,
            error_events=0,
            status="success",
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-new",
            started_at="2026-04-20T09:00:00+00:00",
            finished_at="2026-04-20T09:02:00+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
    finally:
        connection.close()


def test_purge_old_data_deletes_records_before_cutoff(tmp_path: Path) -> None:
    """Delete old rows across all tracked tables and keep recent rows."""
    db_path: Path = tmp_path / "retention.sqlite3"
    _seed_retention_data(db_path)

    summary = purge_old_data(
        db_path=db_path,
        keep_days=10,
        reference_time="2026-04-20T12:00:00+00:00",
    )

    assert summary["deleted"]["price_history"] == 1
    assert summary["deleted"]["audit_events"] == 1
    assert summary["deleted"]["pipeline_runs"] == 1

    history = fetch_price_history(db_path)
    audits = fetch_audit_events(db_path)
    runs = fetch_pipeline_runs(db_path)

    assert len(history) == 1
    assert len(audits) == 1
    assert len(runs) == 1


def test_cleanup_old_data_script_json_output(tmp_path: Path) -> None:
    """Run cleanup script and verify JSON payload structure."""
    db_path: Path = tmp_path / "retention_script.sqlite3"
    _seed_retention_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "cleanup_old_data.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--keep-days",
        "10",
        "--json",
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    payload = json.loads(result.stdout)
    assert "deleted" in payload
    assert "remaining" in payload
