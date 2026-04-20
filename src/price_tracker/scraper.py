"""Web scraping utilities for collecting product price data."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

import requests
from bs4 import BeautifulSoup

from price_tracker.models import ProductRecord

LOGGER: logging.Logger = logging.getLogger("price_tracker.scraper")

PriceLocale = Literal["auto", "en_US", "fr_FR"]


class RequestFetchError(RuntimeError):
    """Raised when HTTP fetching fails after retries."""


class BlockedRequestError(RequestFetchError):
    """Raised when a target appears blocked by anti-bot protections."""


class OutOfStockError(ValueError):
    """Raised when a product page indicates the item is unavailable."""


DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

CURRENCY_MARKERS: dict[str, set[str]] = {
    "USD": {"$", "usd", "us$"},
    "EUR": {"€", "eur"},
    "GBP": {"£", "gbp"},
    "MAD": {"mad", "dh"},
}

BLOCKED_STATUS_CODES: set[int] = {401, 403, 429}
BLOCKED_MARKERS: tuple[str, ...] = (
    "access denied",
    "verify you are human",
    "robot check",
)

OUT_OF_STOCK_MARKERS: tuple[str, ...] = (
    "out of stock",
    "unavailable",
    "sold out",
    "currently unavailable",
)


@dataclass(slots=True)
class ScrapeTarget:
    """Target page definition and CSS selectors for extraction."""

    product_url: str
    title_selector: str
    price_selector: str
    title_fallback_selectors: tuple[str, ...] = ()
    price_fallback_selectors: tuple[str, ...] = ()
    currency: str = "USD"
    price_locale: PriceLocale = "auto"


def fetch_html(
    product_url: str,
    timeout_seconds: int = 15,
    max_retries: int = 3,
    retry_delay_seconds: float = 1.5,
) -> str:
    """Fetch product page HTML.

    Args:
        product_url: Absolute product URL.
        timeout_seconds: Request timeout in seconds.
        max_retries: Maximum number of attempts before failing.
        retry_delay_seconds: Delay multiplier between retries.

    Returns:
        The HTML content as a string.

    Raises:
        BlockedRequestError: If anti-bot blocking appears likely.
        RequestFetchError: If the request fails.
    """
    attempt: int = 1
    while attempt <= max_retries:
        try:
            response: requests.Response = requests.get(
                product_url,
                timeout=timeout_seconds,
                headers=DEFAULT_HEADERS,
            )
            if _looks_like_blocked_response(response.status_code, response.text):
                message = (
                    f"Request blocked for {product_url} with status "
                    f"{response.status_code}."
                )
                raise BlockedRequestError(message)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            response: requests.Response | None = getattr(exc, "response", None)
            if response is not None and _looks_like_blocked_response(
                response.status_code,
                response.text,
            ):
                message = (
                    f"Request blocked for {product_url} with status "
                    f"{response.status_code}."
                )
                raise BlockedRequestError(message) from exc

            if attempt == max_retries:
                message: str = (
                    f"Request failed for {product_url} after {max_retries} attempts: {exc}"
                )
                raise RequestFetchError(message) from exc

            wait_seconds: float = retry_delay_seconds * attempt
            LOGGER.warning(
                "Request attempt %s failed for %s. Retrying in %.1fs.",
                attempt,
                product_url,
                wait_seconds,
            )
            time.sleep(wait_seconds)
            attempt += 1

    raise RequestFetchError(f"Unexpected retry loop termination for {product_url}")


def _looks_like_blocked_response(status_code: int, response_text: str) -> bool:
    """Return True when response metadata/content looks like anti-bot blocking."""
    if status_code in BLOCKED_STATUS_CODES:
        return True

    normalized_text: str = response_text.lower()
    return any(marker in normalized_text for marker in BLOCKED_MARKERS)


def parse_price(price_text: str, price_locale: PriceLocale = "auto") -> float:
    """Extract a numeric price from raw text.

    Args:
        price_text: Raw price text, for example "$1,299.99".
        price_locale: Numeric locale strategy (auto, en_US, fr_FR).

    Returns:
        Parsed float value.

    Raises:
        OutOfStockError: If text indicates product unavailability.
        ValueError: If no numeric value can be parsed.
    """
    cleaned_text: str = price_text.replace("\u00a0", " ").strip()
    normalized_text: str = cleaned_text.lower()
    if any(marker in normalized_text for marker in OUT_OF_STOCK_MARKERS):
        raise OutOfStockError(f"Product appears out of stock: {price_text}")

    match: re.Match[str] | None = re.search(r"\d[\d.,\s]*\d|\d", cleaned_text)
    if match is None:
        raise ValueError(f"Unable to parse price from text: {price_text}")

    token: str = match.group().replace(" ", "")
    normalized: str = _normalize_number_token(token, price_locale)

    try:
        return float(normalized)
    except ValueError as exc:
        raise ValueError(f"Unable to parse price from text: {price_text}") from exc


def _normalize_number_token(token: str, price_locale: PriceLocale = "auto") -> str:
    """Normalize a mixed-format numeric token into float-compatible notation.

    This helper supports common formats like:
    - 1,299.99
    - 1.299,99
    - 1299,99
    - 1299.99
    - 1,299
    - 1.299
    """
    if price_locale == "en_US":
        return token.replace(",", "")

    if price_locale == "fr_FR":
        return token.replace(".", "").replace(",", ".")

    if price_locale != "auto":
        raise ValueError(f"Unsupported price locale: {price_locale}")

    has_comma: bool = "," in token
    has_dot: bool = "." in token

    if has_comma and has_dot:
        if token.rfind(",") > token.rfind("."):
            # Example: 1.299,99 -> 1299.99
            return token.replace(".", "").replace(",", ".")
        # Example: 1,299.99 -> 1299.99
        return token.replace(",", "")

    if has_comma:
        parts: list[str] = token.split(",")
        if len(parts[-1]) in (1, 2):
            return token.replace(".", "").replace(",", ".")
        return token.replace(",", "")

    if has_dot:
        parts = token.split(".")
        if len(parts[-1]) in (1, 2):
            return token.replace(",", "")
        return token.replace(".", "")

    return token


def _warn_if_currency_mismatch(raw_price: str, expected_currency: str) -> str | None:
    """Return warning message when detected currency markers conflict.

    Args:
        raw_price: Raw price text extracted from HTML.
        expected_currency: Currency configured on the scrape target.

    Returns:
        Warning message if mismatch is detected, otherwise None.
    """
    normalized_text: str = raw_price.lower()
    detected_currencies: list[str] = []

    for currency_code, markers in CURRENCY_MARKERS.items():
        if any(marker in normalized_text for marker in markers):
            detected_currencies.append(currency_code)

    if not detected_currencies:
        return None

    normalized_expected: str = expected_currency.upper()
    if normalized_expected not in detected_currencies:
        warning_message: str = (
            f"Currency marker mismatch for expected {normalized_expected}. "
            f"Raw price text: {raw_price}"
        )
        LOGGER.warning(warning_message)
        return warning_message

    return None


def extract_product_record(
    html: str,
    target: ScrapeTarget,
    warnings_out: list[str] | None = None,
) -> ProductRecord:
    """Extract product name and price from HTML using configured selectors.

    Args:
        html: HTML content of a product page.
        target: Scraping configuration for this product.
        warnings_out: Optional collector list for non-fatal warning messages.

    Returns:
        A populated ProductRecord object.

    Raises:
        ValueError: If required elements are missing or invalid.
    """
    soup: BeautifulSoup = BeautifulSoup(html, "html.parser")

    title_tag = _select_first_tag(
        soup=soup,
        primary_selector=target.title_selector,
        fallback_selectors=target.title_fallback_selectors,
    )
    if title_tag is None:
        attempted_selectors: str = ", ".join(
            [target.title_selector, *target.title_fallback_selectors]
        )
        raise ValueError(
            "Missing title element using selectors: "
            f"{attempted_selectors}"
        )

    price_tag = _select_first_tag(
        soup=soup,
        primary_selector=target.price_selector,
        fallback_selectors=target.price_fallback_selectors,
    )
    if price_tag is None:
        attempted_selectors = ", ".join(
            [target.price_selector, *target.price_fallback_selectors]
        )
        raise ValueError(
            "Missing price element using selectors: "
            f"{attempted_selectors}"
        )

    product_name: str = title_tag.get_text(strip=True)
    raw_price: str = price_tag.get_text(strip=True)
    warning_message: str | None = _warn_if_currency_mismatch(raw_price, target.currency)
    if warning_message is not None and warnings_out is not None:
        warnings_out.append(warning_message)
    price: float = parse_price(raw_price, price_locale=target.price_locale)
    scraped_at: str = datetime.now(timezone.utc).isoformat()

    return ProductRecord(
        product_url=target.product_url,
        product_name=product_name,
        price=price,
        currency=target.currency,
        scraped_at=scraped_at,
    )


def _select_first_tag(
    soup: BeautifulSoup,
    primary_selector: str,
    fallback_selectors: tuple[str, ...],
):
    """Return the first matching tag from primary or fallback selectors."""
    selectors: list[str] = [primary_selector, *fallback_selectors]
    for selector in selectors:
        selected_tag = soup.select_one(selector)
        if selected_tag is not None:
            return selected_tag
    return None
