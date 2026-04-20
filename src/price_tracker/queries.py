"""Query helpers for reading price history into pandas."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


def fetch_price_history(db_path: Path) -> pd.DataFrame:
    """Load price history records ordered by timestamp.

    Args:
        db_path: Path to SQLite database.

    Returns:
        DataFrame with columns from the price_history table.

    Raises:
        RuntimeError: If the database query fails.
    """
    query: str = """
    SELECT
        id,
        product_url,
        product_name,
        price,
        currency,
        scraped_at
    FROM price_history
    ORDER BY scraped_at ASC;
    """

    try:
        with sqlite3.connect(db_path) as connection:
            dataframe: pd.DataFrame = pd.read_sql_query(query, connection)
    except sqlite3.Error as exc:
        message: str = f"Failed to query SQLite database at {db_path}: {exc}"
        raise RuntimeError(message) from exc
    except pd.errors.DatabaseError as exc:
        message = f"Pandas failed reading data from {db_path}: {exc}"
        raise RuntimeError(message) from exc

    if dataframe.empty:
        return dataframe

    try:
        # ISO8601 mode accepts mixed timestamp precision (with/without fractional seconds).
        dataframe["scraped_at"] = pd.to_datetime(
            dataframe["scraped_at"],
            utc=True,
            format="ISO8601",
        )
    except (ValueError, TypeError) as exc:
        message = f"Failed to parse scraped_at timestamps: {exc}"
        raise RuntimeError(message) from exc

    return dataframe


def fetch_daily_price_stats(db_path: Path) -> pd.DataFrame:
    """Load daily aggregated price statistics by product.

    Args:
        db_path: Path to SQLite database.

    Returns:
        DataFrame with one row per product per day, including min/max/avg prices.

    Raises:
        RuntimeError: If the database query fails.
    """
    query: str = """
    SELECT
        product_name,
        currency,
        DATE(scraped_at) AS day,
        MIN(price) AS min_price,
        MAX(price) AS max_price,
        AVG(price) AS avg_price,
        COUNT(*) AS observations
    FROM price_history
    GROUP BY product_name, currency, DATE(scraped_at)
    ORDER BY day ASC, product_name ASC;
    """

    try:
        with sqlite3.connect(db_path) as connection:
            dataframe: pd.DataFrame = pd.read_sql_query(query, connection)
    except sqlite3.Error as exc:
        message: str = f"Failed to query daily stats from {db_path}: {exc}"
        raise RuntimeError(message) from exc
    except pd.errors.DatabaseError as exc:
        message = f"Pandas failed reading daily stats from {db_path}: {exc}"
        raise RuntimeError(message) from exc

    if dataframe.empty:
        return dataframe

    try:
        dataframe["day"] = pd.to_datetime(dataframe["day"], utc=True)
    except (ValueError, TypeError) as exc:
        message = f"Failed to parse daily stats dates: {exc}"
        raise RuntimeError(message) from exc

    return dataframe


def fetch_audit_events(db_path: Path) -> pd.DataFrame:
    """Load audit events ordered by newest first.

    Args:
        db_path: Path to SQLite database.

    Returns:
        DataFrame with audit event rows.

    Raises:
        RuntimeError: If the database query fails.
    """
    query: str = """
    SELECT
        id,
        run_id,
        event_time,
        level,
        event_type,
        product_url,
        message
    FROM audit_events
    ORDER BY event_time DESC;
    """

    try:
        with sqlite3.connect(db_path) as connection:
            dataframe: pd.DataFrame = pd.read_sql_query(query, connection)
    except sqlite3.Error as exc:
        message: str = f"Failed to query audit events from {db_path}: {exc}"
        raise RuntimeError(message) from exc
    except pd.errors.DatabaseError as exc:
        message = f"Pandas failed reading audit events from {db_path}: {exc}"
        raise RuntimeError(message) from exc

    if dataframe.empty:
        return dataframe

    try:
        dataframe["event_time"] = pd.to_datetime(
            dataframe["event_time"],
            utc=True,
            format="ISO8601",
        )
    except (ValueError, TypeError) as exc:
        message = f"Failed to parse audit event timestamps: {exc}"
        raise RuntimeError(message) from exc

    return dataframe


def fetch_daily_audit_counts(db_path: Path) -> pd.DataFrame:
    """Load daily warning/error counts from audit events.

    Args:
        db_path: Path to SQLite database.

    Returns:
        DataFrame with one row per day and event level counts.

    Raises:
        RuntimeError: If the database query fails.
    """
    query: str = """
    SELECT
        DATE(event_time) AS day,
        level,
        COUNT(*) AS events_count
    FROM audit_events
    GROUP BY DATE(event_time), level
    ORDER BY day ASC, level ASC;
    """

    try:
        with sqlite3.connect(db_path) as connection:
            dataframe: pd.DataFrame = pd.read_sql_query(query, connection)
    except sqlite3.Error as exc:
        message: str = f"Failed to query daily audit counts from {db_path}: {exc}"
        raise RuntimeError(message) from exc
    except pd.errors.DatabaseError as exc:
        message = f"Pandas failed reading daily audit counts from {db_path}: {exc}"
        raise RuntimeError(message) from exc

    if dataframe.empty:
        return dataframe

    try:
        dataframe["day"] = pd.to_datetime(dataframe["day"], utc=True)
    except (ValueError, TypeError) as exc:
        message = f"Failed to parse daily audit count dates: {exc}"
        raise RuntimeError(message) from exc

    return dataframe


def fetch_pipeline_runs(db_path: Path) -> pd.DataFrame:
    """Load pipeline run summaries ordered by newest start time.

    Args:
        db_path: Path to SQLite database.

    Returns:
        DataFrame with per-run summary rows.

    Raises:
        RuntimeError: If the database query fails.
    """
    query: str = """
    SELECT
        id,
        run_id,
        started_at,
        finished_at,
        total_targets,
        successful_inserts,
        warning_events,
        error_events,
        status
    FROM pipeline_runs
    ORDER BY started_at DESC;
    """

    try:
        with sqlite3.connect(db_path) as connection:
            dataframe: pd.DataFrame = pd.read_sql_query(query, connection)
    except sqlite3.Error as exc:
        message: str = f"Failed to query pipeline runs from {db_path}: {exc}"
        raise RuntimeError(message) from exc
    except pd.errors.DatabaseError as exc:
        message = f"Pandas failed reading pipeline runs from {db_path}: {exc}"
        raise RuntimeError(message) from exc

    if dataframe.empty:
        return dataframe

    try:
        dataframe["started_at"] = pd.to_datetime(
            dataframe["started_at"],
            utc=True,
            format="ISO8601",
        )
        dataframe["finished_at"] = pd.to_datetime(
            dataframe["finished_at"],
            utc=True,
            format="ISO8601",
        )
    except (ValueError, TypeError) as exc:
        message = f"Failed to parse pipeline run timestamps: {exc}"
        raise RuntimeError(message) from exc

    return dataframe
