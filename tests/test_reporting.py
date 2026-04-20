"""Tests for weekly reporting helpers."""

from pathlib import Path

import pandas as pd

from price_tracker.db import get_connection, initialize_database, insert_product_record
from price_tracker.models import ProductRecord
from price_tracker.reporting import build_weekly_price_report, export_weekly_price_report


def _seed_reporting_data(db_path: Path) -> None:
    """Insert deterministic history rows for weekly reporting tests."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        records = [
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=100.0,
                currency="USD",
                scraped_at="2026-04-10T10:00:00+00:00",
            ),
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=110.0,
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
                scraped_at="2026-04-12T10:00:00+00:00",
            ),
            ProductRecord(
                product_url="https://shop.example/item-b",
                product_name="Item B",
                price=45.0,
                currency="USD",
                scraped_at="2026-04-17T11:00:00+00:00",
            ),
        ]
        for record in records:
            insert_product_record(connection, record)
    finally:
        connection.close()


def test_build_weekly_price_report_calculates_expected_metrics() -> None:
    """Calculate weekly changes and aggregates for each product."""
    history_data = pd.DataFrame(
        {
            "product_name": ["Item A", "Item A", "Item B", "Item B"],
            "price": [100.0, 120.0, 50.0, 45.0],
            "scraped_at": pd.to_datetime(
                [
                    "2026-04-13T10:00:00+00:00",
                    "2026-04-17T10:00:00+00:00",
                    "2026-04-12T10:00:00+00:00",
                    "2026-04-17T11:00:00+00:00",
                ],
                utc=True,
            ),
        }
    )

    report = build_weekly_price_report(
        history_data=history_data,
        reference_time=pd.Timestamp("2026-04-18T00:00:00+00:00"),
    )

    assert len(report) == 2

    item_a = report[report["product_name"] == "Item A"].iloc[0]
    assert float(item_a["latest_price"]) == 120.0
    assert float(item_a["weekly_change"]) == 20.0
    assert round(float(item_a["weekly_change_percent"]), 2) == 20.0

    item_b = report[report["product_name"] == "Item B"].iloc[0]
    assert float(item_b["latest_price"]) == 45.0
    assert float(item_b["weekly_change"]) == -5.0
    assert round(float(item_b["weekly_change_percent"]), 2) == -10.0


def test_export_weekly_price_report_writes_csv(tmp_path: Path) -> None:
    """Create a CSV file with weekly report contents from SQLite data."""
    db_path: Path = tmp_path / "reporting.sqlite3"
    output_path: Path = tmp_path / "weekly_report.csv"
    _seed_reporting_data(db_path)

    saved_path = export_weekly_price_report(
        db_path=db_path,
        output_path=output_path,
        reference_time=pd.Timestamp("2026-04-18T00:00:00+00:00"),
    )

    assert saved_path == output_path
    assert output_path.exists()

    exported = pd.read_csv(output_path)
    assert len(exported) == 2
    assert set(exported["product_name"].tolist()) == {"Item A", "Item B"}
