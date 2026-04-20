"""Tests for scraping utilities."""

import pytest

from price_tracker.scraper import (
    OutOfStockError,
    ScrapeTarget,
    extract_product_record,
    parse_price,
)


def test_parse_price_with_currency_and_commas() -> None:
    """Parse a standard currency string into a float."""
    parsed: float = parse_price("$1,299.99")
    assert parsed == 1299.99


def test_parse_price_with_plain_number() -> None:
    """Parse a plain integer number from free text."""
    parsed: float = parse_price("Price today: 49")
    assert parsed == 49.0


def test_parse_price_with_european_format() -> None:
    """Parse values that use dot thousands and comma decimals."""
    parsed: float = parse_price("EUR 1.299,99")
    assert parsed == 1299.99


def test_parse_price_with_space_thousands_and_comma_decimal() -> None:
    """Parse values that use spaces as thousands separators."""
    parsed: float = parse_price("1 299,50 MAD")
    assert parsed == 1299.50


def test_parse_price_with_thousands_dot_and_no_decimals() -> None:
    """Treat dot-separated thousands as integer values when no decimal part exists."""
    parsed: float = parse_price("1.299")
    assert parsed == 1299.0


def test_parse_price_with_locale_en_us_prefers_dot_decimal() -> None:
    """Interpret ambiguous dot notation as decimal in en_US mode."""
    parsed: float = parse_price("1.299", price_locale="en_US")
    assert parsed == 1.299


def test_parse_price_with_locale_fr_fr_prefers_comma_decimal() -> None:
    """Interpret ambiguous comma notation as decimal in fr_FR mode."""
    parsed: float = parse_price("1,299", price_locale="fr_FR")
    assert parsed == 1.299


def test_parse_price_raises_for_invalid_text() -> None:
    """Raise ValueError when no numeric token exists."""
    with pytest.raises(ValueError):
        parse_price("out of stock")


def test_parse_price_raises_out_of_stock_error() -> None:
    """Raise dedicated exception when explicit stock markers are present."""
    with pytest.raises(OutOfStockError):
        parse_price("Currently unavailable")


def test_extract_product_record_warns_on_currency_mismatch(caplog: pytest.LogCaptureFixture) -> None:
        """Log a warning when raw price markers conflict with configured currency."""
        html = """
        <html>
            <body>
                <h1>Test Product</h1>
                <span class='price'>$19.99</span>
            </body>
        </html>
        """
        target = ScrapeTarget(
                product_url="https://example.com/product",
                title_selector="h1",
                price_selector=".price",
                currency="EUR",
                price_locale="en_US",
        )

        with caplog.at_level("WARNING"):
                extract_product_record(html, target)

        assert "Currency marker mismatch" in caplog.text


def test_extract_product_record_collects_warning_messages() -> None:
        """Append non-fatal warnings into the provided collector list."""
        html = """
        <html>
            <body>
                <h1>Test Product</h1>
                <span class='price'>$19.99</span>
            </body>
        </html>
        """
        target = ScrapeTarget(
                product_url="https://example.com/product",
                title_selector="h1",
                price_selector=".price",
                currency="EUR",
                price_locale="en_US",
        )
        warnings: list[str] = []

        extract_product_record(html, target, warnings_out=warnings)

        assert len(warnings) == 1
        assert "Currency marker mismatch" in warnings[0]


def test_extract_product_record_without_currency_marker_does_not_warn(
        caplog: pytest.LogCaptureFixture,
) -> None:
        """Do not warn when no known currency marker appears in the raw text."""
        html = """
        <html>
            <body>
                <h1>Test Product</h1>
                <span class='price'>19.99</span>
            </body>
        </html>
        """
        target = ScrapeTarget(
                product_url="https://example.com/product",
                title_selector="h1",
                price_selector=".price",
                currency="USD",
                price_locale="en_US",
        )

        with caplog.at_level("WARNING"):
                extract_product_record(html, target)

        assert "Currency marker mismatch" not in caplog.text


def test_extract_product_record_uses_fallback_selectors() -> None:
    """Use fallback selectors when primary selectors are no longer valid."""
    html = """
    <html>
        <body>
        <h2 class='title'>Fallback Product</h2>
        <span class='value'>$29.99</span>
        </body>
    </html>
    """
    target = ScrapeTarget(
        product_url="https://example.com/product",
        title_selector="h1.primary-title",
        price_selector=".price.primary",
        title_fallback_selectors=("h2.title",),
        price_fallback_selectors=(".value",),
        currency="USD",
        price_locale="en_US",
    )

    record = extract_product_record(html, target)

    assert record.product_name == "Fallback Product"
    assert record.price == 29.99


def test_extract_product_record_error_lists_all_attempted_selectors() -> None:
    """Raise detailed error including primary and fallback selector attempts."""
    html = """
    <html>
        <body>
        <h2 class='title'>Fallback Product</h2>
        </body>
    </html>
    """
    target = ScrapeTarget(
        product_url="https://example.com/product",
        title_selector="h1.primary-title",
        price_selector=".price.primary",
        title_fallback_selectors=("h2.title",),
        price_fallback_selectors=(".value", ".cost"),
        currency="USD",
        price_locale="en_US",
    )

    with pytest.raises(ValueError) as exc_info:
        extract_product_record(html, target)

    assert "Missing price element using selectors" in str(exc_info.value)
    assert ".price.primary" in str(exc_info.value)
    assert ".value" in str(exc_info.value)
    assert ".cost" in str(exc_info.value)
