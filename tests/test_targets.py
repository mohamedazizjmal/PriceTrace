"""Tests for scrape target configuration validation."""

from __future__ import annotations

import json

import pytest

from price_tracker.scraper import ScrapeTarget
from price_tracker.targets import get_scrape_targets, load_scrape_targets_from_json, validate_scrape_targets


def test_validate_scrape_targets_accepts_valid_config() -> None:
    """Accept a standard single-target configuration."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            title_fallback_selectors=("h2.product-title",),
            price_fallback_selectors=(".offer-price",),
            currency="USD",
            price_locale="en_US",
        )
    ]

    validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_empty_list() -> None:
    """Raise a clear error when no targets are configured."""
    with pytest.raises(ValueError, match="No scrape targets configured"):
        validate_scrape_targets([])


def test_validate_scrape_targets_rejects_duplicate_urls() -> None:
    """Reject duplicate URLs to avoid accidental double scraping."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
    ]

    with pytest.raises(ValueError, match="duplicate product_url"):
        validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_duplicate_selector_values() -> None:
    """Reject fallback selectors that duplicate the primary selector."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            title_fallback_selectors=("h1",),
            price_fallback_selectors=(".price",),
            currency="USD",
            price_locale="en_US",
        )
    ]

    with pytest.raises(ValueError, match="selectors contain duplicate values"):
        validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_invalid_url_scheme() -> None:
    """Reject URLs that do not use HTTP or HTTPS."""
    targets = [
        ScrapeTarget(
            product_url="ftp://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        )
    ]

    with pytest.raises(ValueError, match="must start with http:// or https://"):
        validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_url_without_domain() -> None:
    """Reject malformed URLs that do not include a domain."""
    targets = [
        ScrapeTarget(
            product_url="https:///item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        )
    ]

    with pytest.raises(ValueError, match="must include a valid domain"):
        validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_invalid_currency_code() -> None:
    """Reject currencies that are not 3-letter alphabetic codes."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="US",
            price_locale="en_US",
        )
    ]

    with pytest.raises(ValueError, match="currency must be a 3-letter code"):
        validate_scrape_targets(targets)


def test_validate_scrape_targets_rejects_invalid_price_locale() -> None:
    """Reject unsupported price locale values."""
    targets = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="ar_MA",  # type: ignore[arg-type]
        )
    ]

    with pytest.raises(ValueError, match="price_locale must be one of"):
        validate_scrape_targets(targets)


def test_load_scrape_targets_from_json_parses_valid_file(tmp_path) -> None:
    """Load JSON targets into ScrapeTarget objects."""
    payload = [
        {
            "product_url": "https://shop.example/item-a",
            "title_selector": "h1",
            "price_selector": ".price",
            "title_fallback_selectors": [".product-title"],
            "price_fallback_selectors": [".offer-price"],
            "currency": "USD",
            "price_locale": "en_US",
        }
    ]
    config_path = tmp_path / "targets.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")

    targets = load_scrape_targets_from_json(config_path)

    assert len(targets) == 1
    assert targets[0].product_url == "https://shop.example/item-a"
    assert targets[0].title_fallback_selectors == (".product-title",)
    assert targets[0].price_fallback_selectors == (".offer-price",)


def test_get_scrape_targets_uses_env_override(tmp_path, monkeypatch) -> None:
    """Load targets from PRICE_TRACKER_TARGETS_PATH when provided."""
    payload = [
        {
            "product_url": "https://shop.example/item-a",
            "title_selector": "h1",
            "price_selector": ".price",
            "currency": "USD",
            "price_locale": "en_US",
        }
    ]
    config_path = tmp_path / "targets.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("PRICE_TRACKER_TARGETS_PATH", str(config_path))

    targets = get_scrape_targets()

    assert len(targets) == 1
    assert targets[0].product_url == "https://shop.example/item-a"
