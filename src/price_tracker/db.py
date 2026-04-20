"""SQLite operations for product price history."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from price_tracker.models import ProductRecord


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Create a SQLite connection.

    Args:
        db_path: Path to the SQLite database file.

    Returns:
        sqlite3.Connection instance.

    Raises:
        RuntimeError: If connection cannot be opened.
    """
    try:
        return sqlite3.connect(db_path)
    except sqlite3.Error as exc:
        message: str = f"Failed to connect to database at {db_path}: {exc}"
        raise RuntimeError(message) from exc


def initialize_database(connection: sqlite3.Connection) -> None:
    """Create project tables if they do not exist."""
    create_table_sql: str = """
    CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_url TEXT NOT NULL,
        product_name TEXT NOT NULL,
        price REAL NOT NULL,
        currency TEXT NOT NULL,
        scraped_at TEXT NOT NULL
    );
    """
    create_audit_table_sql: str = """
    CREATE TABLE IF NOT EXISTS audit_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        event_time TEXT NOT NULL,
        level TEXT NOT NULL,
        event_type TEXT NOT NULL,
        product_url TEXT,
        message TEXT NOT NULL
    );
    """
    create_pipeline_runs_table_sql: str = """
    CREATE TABLE IF NOT EXISTS pipeline_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL UNIQUE,
        started_at TEXT NOT NULL,
        finished_at TEXT NOT NULL,
        total_targets INTEGER NOT NULL,
        successful_inserts INTEGER NOT NULL,
        warning_events INTEGER NOT NULL,
        error_events INTEGER NOT NULL,
        status TEXT NOT NULL
    );
    """
    create_price_history_url_time_index_sql: str = """
    CREATE INDEX IF NOT EXISTS idx_price_history_url_time
    ON price_history (product_url, scraped_at DESC);
    """
    create_price_history_time_index_sql: str = """
    CREATE INDEX IF NOT EXISTS idx_price_history_time
    ON price_history (scraped_at DESC);
    """
    create_audit_events_time_level_index_sql: str = """
    CREATE INDEX IF NOT EXISTS idx_audit_events_time_level
    ON audit_events (event_time DESC, level);
    """
    create_pipeline_runs_started_at_index_sql: str = """
    CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started_at
    ON pipeline_runs (started_at DESC);
    """
    try:
        connection.execute(create_table_sql)
        connection.execute(create_audit_table_sql)
        connection.execute(create_pipeline_runs_table_sql)
        connection.execute(create_price_history_url_time_index_sql)
        connection.execute(create_price_history_time_index_sql)
        connection.execute(create_audit_events_time_level_index_sql)
        connection.execute(create_pipeline_runs_started_at_index_sql)
        connection.commit()
    except sqlite3.Error as exc:
        message: str = f"Failed to initialize database schema: {exc}"
        raise RuntimeError(message) from exc


def insert_product_record(connection: sqlite3.Connection, record: ProductRecord) -> None:
    """Insert one product snapshot into the price_history table."""
    insert_sql: str = """
    INSERT INTO price_history (
        product_url,
        product_name,
        price,
        currency,
        scraped_at
    ) VALUES (?, ?, ?, ?, ?);
    """
    values: tuple[str, str, float, str, str] = (
        record.product_url,
        record.product_name,
        record.price,
        record.currency,
        record.scraped_at,
    )

    try:
        connection.execute(insert_sql, values)
        connection.commit()
    except sqlite3.Error as exc:
        message: str = f"Failed to insert product record for {record.product_url}: {exc}"
        raise RuntimeError(message) from exc


def fetch_latest_product_snapshot(
    connection: sqlite3.Connection,
    product_url: str,
) -> tuple[float, str] | None:
    """Fetch the latest stored price and currency for a product URL.

    Args:
        connection: Active SQLite connection.
        product_url: Product URL to query.

    Returns:
        Tuple of (price, currency) when rows exist, otherwise None.
    """
    query_sql: str = """
    SELECT price, currency
    FROM price_history
    WHERE product_url = ?
    ORDER BY scraped_at DESC
    LIMIT 1;
    """

    try:
        row = connection.execute(query_sql, (product_url,)).fetchone()
    except sqlite3.Error as exc:
        message: str = f"Failed to fetch latest snapshot for {product_url}: {exc}"
        raise RuntimeError(message) from exc

    if row is None:
        return None

    return float(row[0]), str(row[1])


def insert_audit_event(
    connection: sqlite3.Connection,
    run_id: str,
    event_time: str,
    level: str,
    event_type: str,
    message: str,
    product_url: str | None = None,
) -> None:
    """Insert one audit event row for scraper health tracking.

    Args:
        connection: Active SQLite connection.
        run_id: Identifier for one pipeline run.
        event_time: UTC timestamp in ISO format.
        level: Event level (for example INFO, WARNING, ERROR).
        event_type: Structured event category.
        message: Human-readable event details.
        product_url: Optional URL related to the event.
    """
    insert_sql: str = """
    INSERT INTO audit_events (
        run_id,
        event_time,
        level,
        event_type,
        product_url,
        message
    ) VALUES (?, ?, ?, ?, ?, ?);
    """
    values: tuple[str, str, str, str, str | None, str] = (
        run_id,
        event_time,
        level,
        event_type,
        product_url,
        message,
    )

    try:
        connection.execute(insert_sql, values)
        connection.commit()
    except sqlite3.Error as exc:
        message_text: str = f"Failed to insert audit event ({event_type}): {exc}"
        raise RuntimeError(message_text) from exc


def insert_pipeline_run_summary(
    connection: sqlite3.Connection,
    run_id: str,
    started_at: str,
    finished_at: str,
    total_targets: int,
    successful_inserts: int,
    warning_events: int,
    error_events: int,
    status: str,
) -> None:
    """Insert one pipeline run summary row.

    Args:
        connection: Active SQLite connection.
        run_id: Unique run identifier.
        started_at: Run start timestamp in UTC ISO format.
        finished_at: Run completion timestamp in UTC ISO format.
        total_targets: Number of configured scrape targets.
        successful_inserts: Number of successful inserts.
        warning_events: Number of warning events generated.
        error_events: Number of error events generated.
        status: Run status string.
    """
    insert_sql: str = """
    INSERT INTO pipeline_runs (
        run_id,
        started_at,
        finished_at,
        total_targets,
        successful_inserts,
        warning_events,
        error_events,
        status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
    """
    values: tuple[str, str, str, int, int, int, int, str] = (
        run_id,
        started_at,
        finished_at,
        total_targets,
        successful_inserts,
        warning_events,
        error_events,
        status,
    )

    try:
        connection.execute(insert_sql, values)
        connection.commit()
    except sqlite3.Error as exc:
        message_text: str = f"Failed to insert pipeline run summary ({run_id}): {exc}"
        raise RuntimeError(message_text) from exc


def insert_pipeline_run_start(
    connection: sqlite3.Connection,
    run_id: str,
    started_at: str,
    total_targets: int,
) -> None:
    """Insert a pipeline run row at startup with running status."""
    insert_sql: str = """
    INSERT INTO pipeline_runs (
        run_id,
        started_at,
        finished_at,
        total_targets,
        successful_inserts,
        warning_events,
        error_events,
        status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
    """
    values: tuple[str, str, str, int, int, int, int, str] = (
        run_id,
        started_at,
        started_at,
        total_targets,
        0,
        0,
        0,
        "running",
    )

    try:
        connection.execute(insert_sql, values)
        connection.commit()
    except sqlite3.Error as exc:
        message_text: str = f"Failed to insert pipeline run start ({run_id}): {exc}"
        raise RuntimeError(message_text) from exc


def update_pipeline_run_summary(
    connection: sqlite3.Connection,
    run_id: str,
    finished_at: str,
    successful_inserts: int,
    warning_events: int,
    error_events: int,
    status: str,
) -> None:
    """Finalize one pipeline run row with output counters and final status."""
    update_sql: str = """
    UPDATE pipeline_runs
    SET
        finished_at = ?,
        successful_inserts = ?,
        warning_events = ?,
        error_events = ?,
        status = ?
    WHERE run_id = ?;
    """
    values: tuple[str, int, int, int, str, str] = (
        finished_at,
        successful_inserts,
        warning_events,
        error_events,
        status,
        run_id,
    )

    try:
        connection.execute(update_sql, values)
        connection.commit()
    except sqlite3.Error as exc:
        message_text: str = f"Failed to update pipeline run summary ({run_id}): {exc}"
        raise RuntimeError(message_text) from exc
