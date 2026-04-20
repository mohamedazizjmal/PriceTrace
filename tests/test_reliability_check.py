"""Tests for reliability threshold checks and CLI behavior."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.db import get_connection, initialize_database, insert_pipeline_run_summary
from price_tracker.queries import fetch_pipeline_runs
from price_tracker.reporting import evaluate_reliability_alerts


def _seed_runs_for_reliability(db_path: Path) -> None:
    """Insert deterministic pipeline runs for reliability test scenarios."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        run_rows = [
            ("run-1", 2, 0, "success"),
            ("run-2", 2, 0, "success"),
            ("run-3", 2, 0, "success"),
            ("run-4", 1, 1, "completed_with_errors"),
            ("run-5", 1, 2, "completed_with_errors"),
            ("run-6", 2, 0, "success"),
        ]
        for index, (run_id, inserted, errors, status) in enumerate(run_rows, start=1):
            insert_pipeline_run_summary(
                connection=connection,
                run_id=run_id,
                started_at=f"2026-04-{10 + index:02d}T08:00:00+00:00",
                finished_at=f"2026-04-{10 + index:02d}T08:01:00+00:00",
                total_targets=2,
                successful_inserts=inserted,
                warning_events=0,
                error_events=errors,
                status=status,
            )
    finally:
        connection.close()


def test_evaluate_reliability_alerts_passes_with_healthy_data(tmp_path: Path) -> None:
    """Pass reliability gate when thresholds are met and enough runs exist."""
    db_path: Path = tmp_path / "reliability_pass.sqlite3"
    _seed_runs_for_reliability(db_path)

    runs = fetch_pipeline_runs(db_path)
    result = evaluate_reliability_alerts(
        pipeline_runs=runs,
        min_success_rate=60.0,
        max_avg_errors_per_run=1.0,
        min_runs=5,
    )

    assert result["pass"] is True
    assert result["total_runs"] == 6
    assert result["reasons"] == []


def test_evaluate_reliability_alerts_fails_for_strict_thresholds(tmp_path: Path) -> None:
    """Fail reliability gate when success/error thresholds are too strict."""
    db_path: Path = tmp_path / "reliability_fail.sqlite3"
    _seed_runs_for_reliability(db_path)

    runs = fetch_pipeline_runs(db_path)
    result = evaluate_reliability_alerts(
        pipeline_runs=runs,
        min_success_rate=90.0,
        max_avg_errors_per_run=0.2,
        min_runs=5,
    )

    assert result["pass"] is False
    assert any("Success rate" in reason for reason in result["reasons"])
    assert any("Average errors/run" in reason for reason in result["reasons"])


def test_run_reliability_check_script_exit_code_and_json(tmp_path: Path) -> None:
    """Return non-zero exit code and JSON reasons when gate fails."""
    db_path: Path = tmp_path / "reliability_script.sqlite3"
    _seed_runs_for_reliability(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_reliability_check.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--min-success-rate",
        "95",
        "--max-avg-errors",
        "0.1",
        "--min-runs",
        "5",
        "--json",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["pass"] is False
    assert payload["total_runs"] == 6
