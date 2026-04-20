"""WooCommerce scraping presets and helpers."""

from __future__ import annotations

from price_tracker.scraper import PriceLocale, ScrapeTarget


def build_woocommerce_target(
    product_url: str,
    currency: str = "USD",
    price_locale: PriceLocale = "auto",
) -> ScrapeTarget:
    """Build a robust default ScrapeTarget for WooCommerce product pages.

    Args:
        product_url: Absolute WooCommerce product URL.
        currency: Expected 3-letter currency code.
        price_locale: Price parsing locale strategy.

    Returns:
        ScrapeTarget prefilled with WooCommerce-focused selectors.
    """
    return ScrapeTarget(
        product_url=product_url,
        title_selector="h1.product_title",
        price_selector="p.price .woocommerce-Price-amount",
        title_fallback_selectors=(
            "h1.product_title.entry-title",
            "h1.entry-title",
            "h1",
        ),
        price_fallback_selectors=(
            "p.price ins .woocommerce-Price-amount",
            "p.price > span.woocommerce-Price-amount",
            "span.woocommerce-Price-amount",
            "p.price",
        ),
        currency=currency,
        price_locale=price_locale,
    )
