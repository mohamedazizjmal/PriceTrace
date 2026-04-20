"""Tests for low-level SQLite helpers."""

from pathlib import Path

from price_tracker.db import (
    fetch_latest_product_snapshot,
    get_connection,
    initialize_database,
    insert_product_record,
)
from price_tracker.models import ProductRecord


def test_fetch_latest_product_snapshot_returns_none_when_missing(tmp_path: Path) -> None:
    """Return None if no snapshots exist for the requested URL."""
    db_path: Path = tmp_path / "db_snapshot_missing.sqlite3"
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        latest_snapshot = fetch_latest_product_snapshot(
            connection=connection,
            product_url="https://shop.example/item-a",
        )
    finally:
        connection.close()

    assert latest_snapshot is None


def test_fetch_latest_product_snapshot_returns_most_recent_record(tmp_path: Path) -> None:
    """Return latest price/currency pair for a product URL by scraped timestamp."""
    db_path: Path = tmp_path / "db_snapshot_latest.sqlite3"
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
                scraped_at="2026-04-18T10:00:00+00:00",
            ),
        )
        insert_product_record(
            connection=connection,
            record=ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=120.0,
                currency="USD",
                scraped_at="2026-04-19T10:00:00+00:00",
            ),
        )

        latest_snapshot = fetch_latest_product_snapshot(
            connection=connection,
            product_url="https://shop.example/item-a",
        )
    finally:
        connection.close()

    assert latest_snapshot == (120.0, "USD")
