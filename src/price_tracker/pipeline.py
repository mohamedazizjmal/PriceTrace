"""End-to-end pipeline orchestration for one scraping run."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from price_tracker.db import (
    fetch_latest_product_snapshot,
    get_connection,
    initialize_database,
    insert_audit_event,
    insert_pipeline_run_start,
    insert_product_record,
    update_pipeline_run_summary,
)
from price_tracker.scraper import (
    BlockedRequestError,
    OutOfStockError,
    RequestFetchError,
    ScrapeTarget,
    extract_product_record,
    fetch_html,
)
from price_tracker.targets import validate_scrape_targets

LOGGER: logging.Logger = logging.getLogger("price_tracker.pipeline")


def run_pipeline_once(targets: list[ScrapeTarget], db_path: Path) -> int:
    """Run one scrape-store cycle for all configured targets.

    Args:
        targets: Product targets with selectors.
        db_path: SQLite database file path.

    Returns:
        Number of successfully stored records.
    """
    successful_inserts: int = 0
    warning_events: int = 0
    error_events: int = 0
    total_targets: int = len(targets)
    run_id: str = str(uuid4())
    started_at: str = datetime.now(timezone.utc).isoformat()
    status: str = "running"

    connection = get_connection(db_path)
    try:
        initialize_database(connection)
        insert_pipeline_run_start(
            connection=connection,
            run_id=run_id,
            started_at=started_at,
            total_targets=total_targets,
        )
        validate_scrape_targets(targets)

        for target in targets:
            warning_messages: list[str] = []
            try:
                html: str = fetch_html(target.product_url)
                record = extract_product_record(html, target, warnings_out=warning_messages)

                latest_snapshot = fetch_latest_product_snapshot(
                    connection=connection,
                    product_url=record.product_url,
                )
                if latest_snapshot is not None:
                    latest_price, latest_currency = latest_snapshot
                    is_unchanged_price: bool = latest_price == record.price
                    is_same_currency: bool = latest_currency == record.currency
                    if is_unchanged_price and is_same_currency:
                        LOGGER.info(
                            "Skipped unchanged price for %s (price=%s %s)",
                            target.product_url,
                            record.price,
                            record.currency,
                        )
                        insert_audit_event(
                            connection=connection,
                            run_id=run_id,
                            event_time=datetime.now(timezone.utc).isoformat(),
                            level="INFO",
                            event_type="unchanged_price_skipped",
                            product_url=target.product_url,
                            message=(
                                "Skipped insert because latest stored snapshot "
                                "has the same price and currency."
                            ),
                        )
                        continue

                insert_product_record(connection, record)
                successful_inserts += 1
                LOGGER.info("Inserted price record for %s", target.product_url)

                for warning_message in warning_messages:
                    warning_events += 1
                    insert_audit_event(
                        connection=connection,
                        run_id=run_id,
                        event_time=datetime.now(timezone.utc).isoformat(),
                        level="WARNING",
                        event_type="currency_mismatch",
                        product_url=target.product_url,
                        message=warning_message,
                    )
            except BlockedRequestError as exc:
                LOGGER.error("Request blocked for %s: %s", target.product_url, exc)
                error_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="ERROR",
                    event_type="request_blocked",
                    product_url=target.product_url,
                    message=str(exc),
                )
            except RequestFetchError as exc:
                LOGGER.error("Request fetch error for %s: %s", target.product_url, exc)
                error_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="ERROR",
                    event_type="request_failed",
                    product_url=target.product_url,
                    message=str(exc),
                )
            except OutOfStockError as exc:
                LOGGER.warning("Out-of-stock product for %s: %s", target.product_url, exc)
                warning_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="WARNING",
                    event_type="out_of_stock",
                    product_url=target.product_url,
                    message=str(exc),
                )
            except RuntimeError as exc:
                LOGGER.error("Runtime error for %s: %s", target.product_url, exc)
                error_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="ERROR",
                    event_type="runtime_error",
                    product_url=target.product_url,
                    message=str(exc),
                )
            except ValueError as exc:
                LOGGER.error("Data parsing error for %s: %s", target.product_url, exc)
                error_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="ERROR",
                    event_type="parsing_error",
                    product_url=target.product_url,
                    message=str(exc),
                )
            except Exception as exc:  # pylint: disable=broad-exception-caught
                LOGGER.error("Unexpected error for %s: %s", target.product_url, exc)
                error_events += 1
                insert_audit_event(
                    connection=connection,
                    run_id=run_id,
                    event_time=datetime.now(timezone.utc).isoformat(),
                    level="ERROR",
                    event_type="unexpected_error",
                    product_url=target.product_url,
                    message=str(exc),
                )

        status = "success" if error_events == 0 else "completed_with_errors"
    except Exception as exc:  # pylint: disable=broad-exception-caught
        status = "failed"
        LOGGER.error("Pipeline failed before completion: %s", exc)
        try:
            insert_audit_event(
                connection=connection,
                run_id=run_id,
                event_time=datetime.now(timezone.utc).isoformat(),
                level="ERROR",
                event_type="pipeline_failed",
                product_url=None,
                message=str(exc),
            )
            error_events += 1
        except RuntimeError as audit_exc:
            LOGGER.error("Failed to insert pipeline_failed audit event: %s", audit_exc)
    finally:
        finished_at: str = datetime.now(timezone.utc).isoformat()
        if "connection" in locals():
            try:
                update_pipeline_run_summary(
                    connection=connection,
                    run_id=run_id,
                    finished_at=finished_at,
                    successful_inserts=successful_inserts,
                    warning_events=warning_events,
                    error_events=error_events,
                    status=status,
                )
            except RuntimeError as exc:
                LOGGER.error("Failed to finalize run summary for %s: %s", run_id, exc)
            connection.close()

    return successful_inserts
