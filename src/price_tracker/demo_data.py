"""Helpers for seeding deterministic demo data into SQLite."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from price_tracker.db import (
    get_connection,
    initialize_database,
    insert_audit_event,
    insert_pipeline_run_summary,
    insert_product_record,
)
from price_tracker.models import ProductRecord


def seed_demo_dataset(
    db_path: Path,
    days: int = 14,
    products_count: int = 3,
    reset_existing: bool = True,
) -> dict[str, int]:
    """Seed deterministic demo rows for portfolio and dashboard walkthroughs.

    Args:
        db_path: SQLite database path.
        days: Number of trailing days to generate.
        products_count: Number of synthetic products to generate.
        reset_existing: Whether to clear existing tables before seeding.

    Returns:
        Summary dictionary with inserted row counts.

    Raises:
        ValueError: If input values are invalid.
        RuntimeError: If database operations fail.
    """
    if days <= 0:
        raise ValueError("days must be greater than 0")
    if products_count <= 0:
        raise ValueError("products_count must be greater than 0")

    connection = get_connection(db_path)
    try:
        initialize_database(connection)

        if reset_existing:
            connection.execute("DELETE FROM price_history;")
            connection.execute("DELETE FROM audit_events;")
            connection.execute("DELETE FROM pipeline_runs;")
            connection.commit()

        base_time = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0)
        inserted_records = 0
        inserted_runs = 0
        inserted_audit_events = 0

        for day_offset in range(days):
            current_day = base_time - timedelta(days=(days - 1 - day_offset))
            run_id = f"demo-run-{day_offset + 1:03d}"

            error_events = 1 if day_offset % 10 == 0 else 0
            warning_events = 1 if day_offset % 4 == 0 else 0
            status = "success" if error_events == 0 else "completed_with_errors"

            for product_index in range(products_count):
                product_url = f"https://demo.shop.example/product-{product_index + 1}"
                product_name = f"Demo Product {product_index + 1}"

                baseline_price = 90.0 + (product_index * 35.0)
                wave_component = ((day_offset % 5) - 2) * 1.75
                trend_component = day_offset * 0.4
                price = round(baseline_price + trend_component + wave_component, 2)

                record = ProductRecord(
                    product_url=product_url,
                    product_name=product_name,
                    price=price,
                    currency="USD",
                    scraped_at=(current_day + timedelta(minutes=product_index * 7)).isoformat(),
                )
                insert_product_record(connection=connection, record=record)
                inserted_records += 1

            insert_pipeline_run_summary(
                connection=connection,
                run_id=run_id,
                started_at=current_day.isoformat(),
                finished_at=(current_day + timedelta(minutes=2)).isoformat(),
                total_targets=products_count,
                successful_inserts=products_count - error_events,
                warning_events=warning_events,
                error_events=error_events,
                status=status,
            )
            inserted_runs += 1

            if warning_events > 0:
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=(current_day + timedelta(minutes=1)).isoformat(),
                    level="WARNING",
                    event_type="currency_mismatch",
                    product_url="https://demo.shop.example/product-1",
                    message="Demo warning: currency marker mismatch.",
                )
                inserted_audit_events += 1

            if error_events > 0:
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=(current_day + timedelta(minutes=1)).isoformat(),
                    level="ERROR",
                    event_type="request_failed",
                    product_url="https://demo.shop.example/product-2",
                    message="Demo error: request failed after retries.",
                )
                inserted_audit_events += 1
    finally:
        connection.close()

    return {
        "price_history_rows": inserted_records,
        "pipeline_runs_rows": inserted_runs,
        "audit_events_rows": inserted_audit_events,
    }
