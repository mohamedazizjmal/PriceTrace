"""Tests for deterministic demo data seeding helpers and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.demo_data import seed_demo_dataset
from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history


def test_seed_demo_dataset_creates_expected_row_counts(tmp_path: Path) -> None:
    """Seed expected number of rows for requested days and product count."""
    db_path: Path = tmp_path / "demo_seed.sqlite3"

    summary = seed_demo_dataset(db_path=db_path, days=5, products_count=2)

    assert summary["price_history_rows"] == 10
    assert summary["pipeline_runs_rows"] == 5

    history = fetch_price_history(db_path)
    runs = fetch_pipeline_runs(db_path)
    events = fetch_audit_events(db_path)

    assert len(history) == 10
    assert len(runs) == 5
    assert len(events) == summary["audit_events_rows"]


def test_seed_demo_dataset_reset_existing_replaces_data(tmp_path: Path) -> None:
    """Reset mode should replace old rows with deterministic new counts."""
    db_path: Path = tmp_path / "demo_reset.sqlite3"

    seed_demo_dataset(db_path=db_path, days=4, products_count=2)
    seed_demo_dataset(db_path=db_path, days=2, products_count=1, reset_existing=True)

    history = fetch_price_history(db_path)
    runs = fetch_pipeline_runs(db_path)

    assert len(history) == 2
    assert len(runs) == 2


def test_bootstrap_demo_data_script_json_output(tmp_path: Path) -> None:
    """Run script as subprocess and verify JSON summary payload."""
    db_path: Path = tmp_path / "demo_script.sqlite3"

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "bootstrap_demo_data.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--days",
        "3",
        "--products",
        "2",
        "--json",
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    payload = json.loads(result.stdout)
    assert payload["price_history_rows"] == 6
    assert payload["pipeline_runs_rows"] == 3
