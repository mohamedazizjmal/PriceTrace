"""Tests for WooCommerce preset target helpers."""

from price_tracker.woocommerce import build_woocommerce_target


def test_build_woocommerce_target_sets_expected_selectors() -> None:
    """Create WooCommerce target with robust default selector strategy."""
    target = build_woocommerce_target(
        product_url="https://shop.example.com/product/sample-item",
        currency="USD",
        price_locale="en_US",
    )

    assert target.product_url == "https://shop.example.com/product/sample-item"
    assert target.title_selector == "h1.product_title"
    assert target.price_selector == "p.price .woocommerce-Price-amount"
    assert "h1" in target.title_fallback_selectors
    assert "span.woocommerce-Price-amount" in target.price_fallback_selectors
    assert target.currency == "USD"
    assert target.price_locale == "en_US"
