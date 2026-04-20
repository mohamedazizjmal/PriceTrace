"""Maintenance helpers for controlling SQLite dataset growth."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from price_tracker.db import get_connection, initialize_database


def purge_old_data(
    db_path: Path,
    keep_days: int = 90,
    vacuum: bool = False,
    reference_time: pd.Timestamp | None = None,
) -> dict[str, Any]:
    """Delete records older than a configurable retention window.

    Args:
        db_path: SQLite database path.
        keep_days: Number of trailing days to keep.
        vacuum: Whether to run VACUUM after deletions.
        reference_time: Optional timestamp used for deterministic cutoff in tests.

    Returns:
        Dictionary with deletion counts and retention metadata.

    Raises:
        ValueError: If keep_days is not positive.
        RuntimeError: If database operations fail.
    """
    if keep_days <= 0:
        raise ValueError("keep_days must be greater than 0")

    now_utc = (
        datetime.now(timezone.utc)
        if reference_time is None
        else pd.to_datetime(reference_time, utc=True).to_pydatetime()
    )
    cutoff = now_utc - timedelta(days=keep_days)
    cutoff_iso = cutoff.isoformat()

    connection = get_connection(db_path)
    try:
        initialize_database(connection)

        deleted_price_history = _delete_before_cutoff(
            connection=connection,
            table_name="price_history",
            column_name="scraped_at",
            cutoff_iso=cutoff_iso,
        )
        deleted_audit_events = _delete_before_cutoff(
            connection=connection,
            table_name="audit_events",
            column_name="event_time",
            cutoff_iso=cutoff_iso,
        )
        deleted_pipeline_runs = _delete_before_cutoff(
            connection=connection,
            table_name="pipeline_runs",
            column_name="started_at",
            cutoff_iso=cutoff_iso,
        )

        if vacuum:
            connection.execute("VACUUM;")

        remaining_price_history = _count_rows(connection, "price_history")
        remaining_audit_events = _count_rows(connection, "audit_events")
        remaining_pipeline_runs = _count_rows(connection, "pipeline_runs")
    except sqlite3.Error as exc:
        raise RuntimeError(f"Failed during data retention cleanup: {exc}") from exc
    finally:
        connection.close()

    return {
        "cutoff_utc": cutoff_iso,
        "keep_days": keep_days,
        "deleted": {
            "price_history": deleted_price_history,
            "audit_events": deleted_audit_events,
            "pipeline_runs": deleted_pipeline_runs,
        },
        "remaining": {
            "price_history": remaining_price_history,
            "audit_events": remaining_audit_events,
            "pipeline_runs": remaining_pipeline_runs,
        },
        "vacuum_applied": vacuum,
    }


def _delete_before_cutoff(
    connection: sqlite3.Connection,
    table_name: str,
    column_name: str,
    cutoff_iso: str,
) -> int:
    """Delete rows older than the cutoff and return affected row count."""
    delete_sql = f"DELETE FROM {table_name} WHERE {column_name} < ?;"
    cursor = connection.execute(delete_sql, (cutoff_iso,))
    connection.commit()
    return int(cursor.rowcount)


def _count_rows(connection: sqlite3.Connection, table_name: str) -> int:
    """Return row count for the given table."""
    query_sql = f"SELECT COUNT(*) FROM {table_name};"
    row = connection.execute(query_sql).fetchone()
    return int(row[0]) if row is not None else 0
