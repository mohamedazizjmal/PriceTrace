"""Tests for combined quality-gate evaluation and CLI behavior."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

from price_tracker.db import get_connection, initialize_database
from price_tracker.reporting import evaluate_quality_gates


def test_evaluate_quality_gates_passes_when_both_components_pass() -> None:
    """Return pass when both reliability and freshness checks pass."""
    history_data = pd.DataFrame(
        {
            "product_name": ["A", "B"],
            "price": [10.0, 11.0],
            "scraped_at": pd.to_datetime(
                ["2026-04-20T08:00:00+00:00", "2026-04-20T09:00:00+00:00"],
                utc=True,
            ),
        }
    )
    pipeline_runs = pd.DataFrame(
        {
            "status": ["success", "success", "completed_with_errors"],
            "error_events": [0, 0, 1],
        }
    )

    result = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=60.0,
        max_avg_errors_per_run=1.0,
        min_runs=3,
        max_age_hours=4.0,
        min_records=2,
        reference_time=pd.Timestamp("2026-04-20T10:00:00+00:00"),
    )

    assert result["pass"] is True
    assert result["reliability"]["pass"] is True
    assert result["freshness"]["pass"] is True
    assert result["failure_reasons"] == []


def test_evaluate_quality_gates_collects_component_failures() -> None:
    """Aggregate reliability and freshness failure reasons in one payload."""
    history_data = pd.DataFrame(
        {
            "product_name": ["A"],
            "price": [10.0],
            "scraped_at": pd.to_datetime(["2026-04-18T08:00:00+00:00"], utc=True),
        }
    )
    pipeline_runs = pd.DataFrame(
        {
            "status": ["completed_with_errors", "completed_with_errors"],
            "error_events": [2, 1],
        }
    )

    result = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=80.0,
        max_avg_errors_per_run=0.5,
        min_runs=5,
        max_age_hours=12.0,
        min_records=2,
        reference_time=pd.Timestamp("2026-04-20T10:00:00+00:00"),
    )

    assert result["pass"] is False
    assert result["reliability"]["pass"] is False
    assert result["freshness"]["pass"] is False
    assert any(reason.startswith("reliability:") for reason in result["failure_reasons"])
    assert any(reason.startswith("freshness:") for reason in result["failure_reasons"])


def test_run_quality_gates_script_exit_code_and_json(tmp_path: Path) -> None:
    """Return non-zero exit code and JSON payload when gates fail."""
    # Reuse project scripts against an empty DB path (no records/runs => fail by thresholds)
    db_path: Path = tmp_path / "quality_script.sqlite3"
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
    finally:
        connection.close()

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_quality_gates.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--json",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["pass"] is False
