"""Tests for README results snapshot update script."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from price_tracker.db import get_connection, initialize_database, insert_pipeline_run_summary, insert_product_record
from price_tracker.models import ProductRecord


def _seed_readme_results_data(db_path: Path) -> None:
    """Insert deterministic rows for README snapshot update test."""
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


def test_update_readme_results_script_updates_marker_section(tmp_path: Path) -> None:
    """Update README marker block with generated snapshot values."""
    db_path: Path = tmp_path / "snapshot.sqlite3"
    readme_path: Path = tmp_path / "README.md"
    _seed_readme_results_data(db_path)

    readme_path.write_text(
        "# Demo\n\n## Results Snapshot\n<!-- RESULTS_SNAPSHOT:START -->\nPlaceholder\n<!-- RESULTS_SNAPSHOT:END -->\n",
        encoding="utf-8",
    )

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "update_readme_results.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--readme-path",
        str(readme_path),
        "--min-success-rate",
        "50",
        "--max-avg-errors",
        "1.0",
        "--min-runs",
        "1",
        "--max-age-hours",
        "72",
        "--min-records",
        "1",
    ]

    subprocess.run(command, check=True, capture_output=True, text=True)

    updated = readme_path.read_text(encoding="utf-8")
    assert "Placeholder" not in updated
    assert "Tracked products" in updated
    assert "Quality gates status" in updated
