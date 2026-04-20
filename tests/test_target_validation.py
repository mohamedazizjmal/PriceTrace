"""Tests for live target validation helpers."""

from __future__ import annotations

from price_tracker.scraper import ScrapeTarget
from price_tracker.target_validation import validate_targets_live


def test_validate_targets_live_passes_when_fetch_and_parse_succeed(monkeypatch) -> None:
    """Report pass when all targets fetch and parse successfully."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        )
    ]

    def fake_fetch_html(product_url: str, timeout_seconds: int = 15, **_: object) -> str:
        assert product_url == "https://shop.example/item-a"
        assert timeout_seconds == 20
        return """
        <html>
            <body>
                <h1>Item A</h1>
                <span class='price'>$10.00</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.target_validation.fetch_html", fake_fetch_html)

    summary = validate_targets_live(targets=targets, timeout_seconds=20)

    assert summary["overall_pass"] is True
    assert summary["passed_targets"] == 1
    assert summary["failed_targets"] == 0
    assert summary["results"][0]["status"] == "passed"
    assert summary["results"][0]["product_name"] == "Item A"
    assert summary["results"][0]["price"] == 10.0


def test_validate_targets_live_collects_failure_errors(monkeypatch) -> None:
    """Collect per-target failures without crashing whole validation run."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
        ScrapeTarget(
            product_url="https://shop.example/item-b",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
    ]

    def fake_fetch_html(product_url: str, timeout_seconds: int = 15, **_: object) -> str:
        if product_url.endswith("item-b"):
            raise RuntimeError("Request failed for item-b")
        return """
        <html>
            <body>
                <h1>Item A</h1>
                <span class='price'>$10.00</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.target_validation.fetch_html", fake_fetch_html)

    summary = validate_targets_live(targets=targets)

    assert summary["overall_pass"] is False
    assert summary["passed_targets"] == 1
    assert summary["failed_targets"] == 1

    failed_result = [row for row in summary["results"] if row["status"] == "failed"][0]
    assert "Request failed for item-b" in failed_result["error"]
