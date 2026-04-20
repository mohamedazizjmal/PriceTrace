"""Tests for SQLite query helpers."""

from pathlib import Path

from price_tracker.db import (
    get_connection,
    initialize_database,
    insert_audit_event,
    insert_pipeline_run_summary,
    insert_product_record,
)
from price_tracker.models import ProductRecord
from price_tracker.queries import (
    fetch_audit_events,
    fetch_daily_audit_counts,
    fetch_daily_price_stats,
    fetch_pipeline_runs,
    fetch_price_history,
)


def _seed_records(db_path: Path) -> None:
    """Insert sample records into a temporary SQLite database."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=10.0,
                currency="USD",
                scraped_at="2026-04-17T10:00:00+00:00",
            ),
        )
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=12.0,
                currency="USD",
                scraped_at="2026-04-17T14:00:00+00:00",
            ),
        )
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=9.0,
                currency="USD",
                scraped_at="2026-04-18T11:00:00+00:00",
            ),
        )
    finally:
        connection.close()


def _seed_audit_events(db_path: Path) -> None:
    """Insert sample audit events into a temporary SQLite database."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_audit_event(
            connection=connection,
            run_id="run-1",
            event_time="2026-04-17T10:00:00+00:00",
            level="WARNING",
            event_type="currency_mismatch",
            product_url="https://shop.example/item-a",
            message="Currency marker mismatch for expected EUR.",
        )
        insert_audit_event(
            connection=connection,
            run_id="run-1",
            event_time="2026-04-17T11:00:00+00:00",
            level="ERROR",
            event_type="runtime_error",
            product_url="https://shop.example/item-a",
            message="Request failed for target.",
        )
        insert_audit_event(
            connection=connection,
            run_id="run-2",
            event_time="2026-04-18T09:00:00+00:00",
            level="WARNING",
            event_type="currency_mismatch",
            product_url="https://shop.example/item-b",
            message="Currency marker mismatch for expected USD.",
        )
    finally:
        connection.close()


def _seed_pipeline_runs(db_path: Path) -> None:
    """Insert sample pipeline run summary rows."""
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at="2026-04-17T08:00:00+00:00",
            finished_at="2026-04-17T08:02:00+00:00",
            total_targets=2,
            successful_inserts=2,
            warning_events=0,
            error_events=0,
            status="success",
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-2",
            started_at="2026-04-18T08:00:00+00:00",
            finished_at="2026-04-18T08:03:00+00:00",
            total_targets=2,
            successful_inserts=1,
            warning_events=1,
            error_events=1,
            status="completed_with_errors",
        )
    finally:
        connection.close()


def test_fetch_price_history_returns_rows(tmp_path: Path) -> None:
    """Return full history rows ordered by time."""
    db_path: Path = tmp_path / "test_history.sqlite3"
    _seed_records(db_path)

    dataframe = fetch_price_history(db_path)

    assert len(dataframe) == 3
    assert list(dataframe["price"]) == [10.0, 12.0, 9.0]


def test_fetch_daily_price_stats_aggregates_per_day(tmp_path: Path) -> None:
    """Aggregate daily min, max, average, and count values correctly."""
    db_path: Path = tmp_path / "test_daily.sqlite3"
    _seed_records(db_path)

    stats = fetch_daily_price_stats(db_path)

    assert len(stats) == 2

    first_day = stats.iloc[0]
    second_day = stats.iloc[1]

    assert float(first_day["min_price"]) == 10.0
    assert float(first_day["max_price"]) == 12.0
    assert round(float(first_day["avg_price"]), 2) == 11.0
    assert int(first_day["observations"]) == 2

    assert float(second_day["min_price"]) == 9.0
    assert float(second_day["max_price"]) == 9.0
    assert round(float(second_day["avg_price"]), 2) == 9.0
    assert int(second_day["observations"]) == 1


def test_fetch_audit_events_returns_newest_first(tmp_path: Path) -> None:
    """Return audit events in descending timestamp order."""
    db_path: Path = tmp_path / "test_audit_events.sqlite3"
    _seed_audit_events(db_path)

    events = fetch_audit_events(db_path)

    assert len(events) == 3
    assert list(events["level"]) == ["WARNING", "ERROR", "WARNING"]


def test_fetch_daily_audit_counts_aggregates_by_day_and_level(tmp_path: Path) -> None:
    """Aggregate daily counts for warning and error events."""
    db_path: Path = tmp_path / "test_audit_counts.sqlite3"
    _seed_audit_events(db_path)

    counts = fetch_daily_audit_counts(db_path)

    assert len(counts) == 3

    first_row = counts.iloc[0]
    second_row = counts.iloc[1]
    third_row = counts.iloc[2]

    assert first_row["level"] == "ERROR"
    assert int(first_row["events_count"]) == 1

    assert second_row["level"] == "WARNING"
    assert int(second_row["events_count"]) == 1

    assert third_row["level"] == "WARNING"
    assert int(third_row["events_count"]) == 1


def test_fetch_pipeline_runs_returns_newest_first(tmp_path: Path) -> None:
    """Return pipeline run summaries ordered by start time descending."""
    db_path: Path = tmp_path / "test_pipeline_runs.sqlite3"
    _seed_pipeline_runs(db_path)

    runs = fetch_pipeline_runs(db_path)

    assert len(runs) == 2
    assert list(runs["run_id"]) == ["run-2", "run-1"]
    assert list(runs["status"]) == ["completed_with_errors", "success"]


def test_fetch_price_history_parses_mixed_iso8601_precision(tmp_path: Path) -> None:
    """Parse timestamps with and without fractional seconds in one result set."""
    db_path: Path = tmp_path / "test_mixed_history.sqlite3"
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=10.0,
                currency="USD",
                scraped_at="2026-04-20T17:17:34+00:00",
            ),
        )
        insert_product_record(
            connection,
            ProductRecord(
                product_url="https://shop.example/item-a",
                product_name="Item A",
                price=10.5,
                currency="USD",
                scraped_at="2026-04-20T17:17:34.836212+00:00",
            ),
        )
    finally:
        connection.close()

    dataframe = fetch_price_history(db_path)

    assert len(dataframe) == 2
    scraped_dtype = str(dataframe["scraped_at"].dtype)
    assert "datetime64" in scraped_dtype
    assert "UTC" in scraped_dtype


def test_fetch_pipeline_runs_parses_mixed_iso8601_precision(tmp_path: Path) -> None:
    """Parse started/finished timestamps with mixed precision safely."""
    db_path: Path = tmp_path / "test_mixed_pipeline_runs.sqlite3"
    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-1",
            started_at="2026-04-20T09:00:00+00:00",
            finished_at="2026-04-20T09:02:00+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
        insert_pipeline_run_summary(
            connection=connection,
            run_id="run-2",
            started_at="2026-04-20T17:17:34.836212+00:00",
            finished_at="2026-04-20T17:18:00.000001+00:00",
            total_targets=1,
            successful_inserts=1,
            warning_events=0,
            error_events=0,
            status="success",
        )
    finally:
        connection.close()

    runs = fetch_pipeline_runs(db_path)

    assert len(runs) == 2
    started_dtype = str(runs["started_at"].dtype)
    finished_dtype = str(runs["finished_at"].dtype)
    assert "datetime64" in started_dtype
    assert "UTC" in started_dtype
    assert "datetime64" in finished_dtype
    assert "UTC" in finished_dtype
