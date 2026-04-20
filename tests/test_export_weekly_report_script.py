"""End-to-end tests for the weekly report export script."""

from pathlib import Path
import subprocess
import sys

import pandas as pd

from price_tracker.db import get_connection, initialize_database, insert_product_record
from price_tracker.models import ProductRecord


def _seed_script_test_data(db_path: Path) -> None:
    """Insert deterministic rows so script output can be validated."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        records = [
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=100.0,
                currency="USD",
                scraped_at="2026-04-13T10:00:00+00:00",
            ),
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=120.0,
                currency="USD",
                scraped_at="2026-04-17T10:00:00+00:00",
            ),
            ProductRecord(
                product_url="https://shop.example/item-b",
                product_name="Item B",
                price=50.0,
                currency="USD",
                scraped_at="2026-04-14T09:00:00+00:00",
            ),
            ProductRecord(
                product_url="https://shop.example/item-b",
                product_name="Item B",
                price=45.0,
                currency="USD",
                scraped_at="2026-04-17T09:00:00+00:00",
            ),
        ]
        for record in records:
            insert_product_record(connection, record)
    finally:
        connection.close()


def test_export_weekly_report_script_generates_csv(tmp_path: Path) -> None:
    """Run script as subprocess and verify output CSV is created."""
    db_path: Path = tmp_path / "script_report.sqlite3"
    output_path: Path = tmp_path / "weekly_script_output.csv"
    _seed_script_test_data(db_path)

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "export_weekly_report.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-path",
        str(output_path),
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    assert "Weekly report exported" in result.stdout
    assert output_path.exists()

    exported = pd.read_csv(output_path)
    assert len(exported) == 2
    assert set(exported["product_name"].tolist()) == {"Item A", "Item B"}
