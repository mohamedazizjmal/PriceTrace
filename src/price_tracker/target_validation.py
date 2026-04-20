"""Live validation helpers for scrape target health checks."""

from __future__ import annotations

from typing import Any

from price_tracker.scraper import ScrapeTarget, extract_product_record, fetch_html
from price_tracker.targets import validate_scrape_targets


def validate_targets_live(
    targets: list[ScrapeTarget],
    timeout_seconds: int = 15,
) -> dict[str, Any]:
    """Validate scrape targets by performing live fetch and parse checks.

    Args:
        targets: Configured scrape targets.
        timeout_seconds: Request timeout used per target fetch.

    Returns:
        Dictionary with per-target validation results and overall pass/fail status.

    Raises:
        ValueError: If target configuration is invalid.
    """
    validate_scrape_targets(targets)

    results: list[dict[str, Any]] = []
    passed_targets: int = 0
    failed_targets: int = 0

    for target in targets:
        target_result: dict[str, Any] = {
            "product_url": target.product_url,
            "status": "failed",
            "product_name": None,
            "price": None,
            "currency": target.currency,
            "warnings": [],
            "error": None,
        }

        try:
            html = fetch_html(
                product_url=target.product_url,
                timeout_seconds=timeout_seconds,
            )
            warning_messages: list[str] = []
            record = extract_product_record(
                html=html,
                target=target,
                warnings_out=warning_messages,
            )
            target_result["status"] = "passed"
            target_result["product_name"] = record.product_name
            target_result["price"] = record.price
            target_result["warnings"] = warning_messages
            passed_targets += 1
        except Exception as exc:  # pylint: disable=broad-exception-caught
            target_result["error"] = str(exc)
            failed_targets += 1

        results.append(target_result)

    return {
        "overall_pass": failed_targets == 0,
        "total_targets": len(targets),
        "passed_targets": passed_targets,
        "failed_targets": failed_targets,
        "results": results,
    }
