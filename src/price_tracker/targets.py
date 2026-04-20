"""Central place to configure scraping targets."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import cast
from urllib.parse import urlparse

from price_tracker.config import SCRAPE_TARGETS_PATH
from price_tracker.scraper import PriceLocale, ScrapeTarget

VALID_PRICE_LOCALES: set[str] = {"auto", "en_US", "fr_FR"}


def load_scrape_targets_from_json(config_path: Path) -> list[ScrapeTarget]:
    """Load scrape targets from a JSON file.

    Expected JSON format:
    [
      {
        "product_url": "https://shop.example/item-a",
        "title_selector": "h1",
        "price_selector": ".price",
        "title_fallback_selectors": [".product-title"],
        "price_fallback_selectors": [".offer-price"],
        "currency": "USD",
        "price_locale": "en_US"
      }
    ]

    Args:
        config_path: Path to JSON config file.

    Returns:
        Parsed list of ScrapeTarget objects.

    Raises:
        ValueError: If JSON structure is invalid.
    """
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Unable to read targets JSON at {config_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in targets file {config_path}: {exc}") from exc

    if not isinstance(payload, list):
        raise ValueError("Targets JSON must be a list of target objects.")

    targets: list[ScrapeTarget] = []
    for index, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Target #{index}: each target must be a JSON object.")

        try:
            product_url = str(item["product_url"])
            title_selector = str(item["title_selector"])
            price_selector = str(item["price_selector"])
        except KeyError as exc:
            raise ValueError(f"Target #{index}: missing required key {exc}.") from exc

        title_fallback = item.get("title_fallback_selectors", [])
        price_fallback = item.get("price_fallback_selectors", [])

        if not isinstance(title_fallback, list) or not all(
            isinstance(value, str) for value in title_fallback
        ):
            raise ValueError(
                f"Target #{index}: title_fallback_selectors must be a list of strings."
            )
        if not isinstance(price_fallback, list) or not all(
            isinstance(value, str) for value in price_fallback
        ):
            raise ValueError(
                f"Target #{index}: price_fallback_selectors must be a list of strings."
            )

        targets.append(
            ScrapeTarget(
                product_url=product_url,
                title_selector=title_selector,
                price_selector=price_selector,
                title_fallback_selectors=tuple(title_fallback),
                price_fallback_selectors=tuple(price_fallback),
                currency=str(item.get("currency", "USD")),
                price_locale=cast(
                    PriceLocale,
                    str(item.get("price_locale", "auto")),
                ),
            )
        )

    return targets


def validate_scrape_targets(targets: list[ScrapeTarget]) -> None:
    """Validate target definitions before running scraping jobs.

    Args:
        targets: Configured scrape targets.

    Raises:
        ValueError: If one or more target definitions are invalid.
    """
    if not targets:
        raise ValueError("No scrape targets configured.")

    errors: list[str] = []
    seen_urls: set[str] = set()

    for index, target in enumerate(targets, start=1):
        prefix: str = f"Target #{index} ({target.product_url})"

        if not target.product_url.strip():
            errors.append(f"{prefix}: product_url cannot be empty.")
        else:
            parsed_url = urlparse(target.product_url)
            if parsed_url.scheme not in {"http", "https"}:
                errors.append(
                    f"{prefix}: product_url must start with http:// or https://."
                )
            if not parsed_url.netloc:
                errors.append(f"{prefix}: product_url must include a valid domain.")

        if not target.title_selector.strip():
            errors.append(f"{prefix}: title_selector cannot be empty.")
        if not target.price_selector.strip():
            errors.append(f"{prefix}: price_selector cannot be empty.")

        normalized_currency: str = target.currency.strip().upper()
        if len(normalized_currency) != 3 or not normalized_currency.isalpha():
            errors.append(
                f"{prefix}: currency must be a 3-letter code such as USD or EUR."
            )

        if target.price_locale not in VALID_PRICE_LOCALES:
            errors.append(
                f"{prefix}: price_locale must be one of {sorted(VALID_PRICE_LOCALES)}."
            )

        if target.product_url in seen_urls:
            errors.append(f"{prefix}: duplicate product_url detected.")
        seen_urls.add(target.product_url)

        title_selectors: set[str] = {target.title_selector, *target.title_fallback_selectors}
        if len(title_selectors) != (1 + len(target.title_fallback_selectors)):
            errors.append(
                f"{prefix}: title selectors contain duplicate values across primary/fallbacks."
            )

        price_selectors: set[str] = {target.price_selector, *target.price_fallback_selectors}
        if len(price_selectors) != (1 + len(target.price_fallback_selectors)):
            errors.append(
                f"{prefix}: price selectors contain duplicate values across primary/fallbacks."
            )

    if errors:
        joined_errors: str = "\n".join(errors)
        raise ValueError(f"Invalid scrape target configuration:\n{joined_errors}")


def get_scrape_targets(config_path: Path | None = None) -> list[ScrapeTarget]:
    """Return the list of configured product scraping targets.

    Replace these sample targets with real product URLs and valid CSS selectors.
    Set price_locale to enforce deterministic number parsing rules per website.
    """
    env_override = os.getenv("PRICE_TRACKER_TARGETS_PATH", "").strip()
    if config_path is not None:
        resolved_path = config_path
    elif env_override:
        resolved_path = Path(env_override)
    else:
        resolved_path = SCRAPE_TARGETS_PATH

    if resolved_path.exists():
        targets = load_scrape_targets_from_json(resolved_path)
        validate_scrape_targets(targets)
        return targets

    fallback_targets = [
        ScrapeTarget(
            product_url="https://example.com/product-1",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        )
    ]
    validate_scrape_targets(fallback_targets)
    return fallback_targets
