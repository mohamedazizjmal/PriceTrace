"""Tests for data freshness checks and CLI behavior."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

from price_tracker.db import get_connection, initialize_database, insert_product_record
from price_tracker.models import ProductRecord
from price_tracker.reporting import evaluate_data_freshness


def _seed_freshness_data(db_path: Path) -> None:
    """Insert deterministic history rows for freshness evaluations."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=99.0,
                currency="USD",
                scraped_at="2026-04-19T10:00:00+00:00",
            ),
        )
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-b",
                product_name="Item B",
                price=109.0,
                currency="USD",
                scraped_at="2026-04-20T08:00:00+00:00",
            ),
        )
    finally:
        connection.close()


def test_evaluate_data_freshness_passes_for_recent_data() -> None:
    """Pass freshness checks when latest record is within age threshold."""
    history_data = pd.DataFrame(
        {
            "scraped_at": pd.to_datetime(
                ["2026-04-20T08:00:00+00:00", "2026-04-20T09:00:00+00:00"],
                utc=True,
            ),
            "product_name": ["Item A", "Item B"],
            "price": [10.0, 11.0],
        }
    )

    result = evaluate_data_freshness(
        history_data=history_data,
        max_age_hours=4.0,
        min_records=2,
        reference_time=pd.Timestamp("2026-04-20T10:00:00+00:00"),
    )

    assert result["pass"] is True
    assert result["reasons"] == []


def test_evaluate_data_freshness_fails_for_stale_or_missing_data() -> None:
    """Fail freshness checks when data is stale and record count is insufficient."""
    history_data = pd.DataFrame(
        {
            "scraped_at": pd.to_datetime(["2026-04-18T08:00:00+00:00"], utc=True),
            "product_name": ["Item A"],
            "price": [10.0],
        }
    )

    result = evaluate_data_freshness(
        history_data=history_data,
        max_age_hours=12.0,
        min_records=2,
        reference_time=pd.Timestamp("2026-04-20T10:00:00+00:00"),
    )

    assert result["pass"] is False
    assert any("Insufficient records" in reason for reason in result["reasons"])
    assert any("Latest scrape age" in reason for reason in result["reasons"])


def test_run_freshness_check_script_returns_failure_exit_code(tmp_path: Path) -> None:
    """Return non-zero exit code and reasons when freshness thresholds fail."""
    db_path: Path = tmp_path / "freshness_script.sqlite3"
    _seed_freshness_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_freshness_check.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--max-age-hours",
        "1",
        "--min-records",
        "5",
        "--json",
    ]

    result = subprocess.run(command, check=False, capture_output=True, text=True)

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["pass"] is False
    assert payload["total_records"] == 2
