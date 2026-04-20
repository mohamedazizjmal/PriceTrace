"""Tests for operational cycle orchestration and CLI behavior."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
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
from price_tracker.ops import run_ops_cycle
from price_tracker.queries import fetch_price_history


def _seed_ops_data(db_path: Path) -> None:
    """Insert old and recent rows for cleanup and rollback assertions."""
    now = datetime.now(timezone.utc)
    old_time = (now - timedelta(days=200)).isoformat()
    recent_time = (now - timedelta(hours=1)).isoformat()

    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/old",
                product_name="Old Item",
                price=10.0,
                currency="USD",
                scraped_at=old_time,
            ),
        )
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/new",
                product_name="New Item",
                price=20.0,
                currency="USD",
                scraped_at=recent_time,
            ),
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at=recent_time,
            finished_at=recent_time,
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
    finally:
        connection.close()


def test_run_ops_cycle_success_path(tmp_path: Path) -> None:
    """Run full ops cycle and generate bundle/summary/readme updates."""
    db_path: Path = tmp_path / "ops_success.sqlite3"
    output_dir: Path = tmp_path / "ops_out"
    readme_path: Path = tmp_path / "README.md"
    _seed_ops_data(db_path)

    readme_path.write_text(
        "# Demo\n<!-- RESULTS_SNAPSHOT:START -->\nPlaceholder\n<!-- RESULTS_SNAPSHOT:END -->\n",
        encoding="utf-8",
    )

    result = run_ops_cycle(
        db_path=db_path,
        output_dir=output_dir,
        readme_path=readme_path,
        keep_days=90,
        run_cleanup=True,
        update_readme=True,
        rollback_on_failure=True,
        min_success_rate=50.0,
        max_avg_errors_per_run=1.0,
        min_runs=1,
        max_age_hours=48.0,
        min_records=1,
    )

    assert result["success"] is True
    assert result["rollback_applied"] is False
    assert result["bundle"] is not None
    assert Path(result["executive_summary_path"]).exists()

    updated_readme = readme_path.read_text(encoding="utf-8")
    assert "Placeholder" not in updated_readme


def test_run_ops_cycle_rolls_back_when_readme_update_fails(tmp_path: Path) -> None:
    """Restore original DB state when late-stage README update fails."""
    db_path: Path = tmp_path / "ops_rollback.sqlite3"
    output_dir: Path = tmp_path / "ops_out"
    bad_readme_path: Path = tmp_path / "README_bad.md"
    _seed_ops_data(db_path)

    bad_readme_path.write_text("# Missing markers", encoding="utf-8")

    before_count = len(fetch_price_history(db_path))
    result = run_ops_cycle(
        db_path=db_path,
        output_dir=output_dir,
        readme_path=bad_readme_path,
        keep_days=90,
        run_cleanup=True,
        update_readme=True,
        rollback_on_failure=True,
        min_success_rate=50.0,
        max_avg_errors_per_run=1.0,
        min_runs=1,
        max_age_hours=48.0,
        min_records=1,
    )
    after_count = len(fetch_price_history(db_path))

    assert result["success"] is False
    assert result["rollback_applied"] is True
    assert before_count == 2
    assert after_count == before_count


def test_run_ops_cycle_script_json_output(tmp_path: Path) -> None:
    """Run ops-cycle CLI with safe flags and validate JSON payload."""
    db_path: Path = tmp_path / "ops_script.sqlite3"
    output_dir: Path = tmp_path / "ops_script_out"
    _seed_ops_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_ops_cycle.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-dir",
        str(output_dir),
        "--skip-readme-update",
        "--keep-days",
        "90",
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
        "--json",
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)
    payload = json.loads(result.stdout)

    assert payload["success"] is True
    assert payload["rollback_applied"] is False
